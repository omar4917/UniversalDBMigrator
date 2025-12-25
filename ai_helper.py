"""
AI Helper Module
Provides AI-assisted error diagnosis and fix suggestions for database migration.

Supported providers:
- Gemini (Google AI)
- Claude (Anthropic)
- OpenAI (GPT)
"""

import json
import urllib.request
import urllib.error


class AIHelper:
    """AI assistant for migration error diagnosis"""
    
    PROVIDERS = {
        'Gemini': {
            'url': 'https://generativelanguage.googleapis.com/v1beta/models/gemini-pro:generateContent',
            'model': 'gemini-pro'
        },
        'Claude': {
            'url': 'https://api.anthropic.com/v1/messages',
            'model': 'claude-3-haiku-20240307'
        },
        'OpenAI': {
            'url': 'https://api.openai.com/v1/chat/completions',
            'model': 'gpt-4o-mini'
        }
    }
    
    SYSTEM_PROMPT = """You are a database migration expert assistant integrated into a Universal Database Migrator tool.

The tool supports: PostgreSQL, MSSQL, MySQL, MariaDB, SQLite, Oracle, MongoDB.

When analyzing migration errors:
1. Identify the root cause (type mismatch, constraint issue, encoding, etc.)
2. Suggest a specific fix (SQL, type conversion, or workaround)
3. Be concise - the user sees this in a log window

Format your response as:
CAUSE: [brief cause]
FIX: [specific fix or SQL]
"""
    
    def __init__(self, provider='Gemini', api_key=None, log_callback=None):
        self.provider = provider
        self.api_key = api_key
        self.log_callback = log_callback or print
        self.enabled = bool(api_key)
    
    def log(self, message):
        self.log_callback(message)
    
    def test_connection(self) -> tuple:
        """Test API connection. Returns (success, message)"""
        if not self.api_key:
            return False, "No API key provided"
        
        try:
            response = self._call_api("Say 'OK' if you can hear me.")
            if response:
                return True, f"{self.provider} connected successfully"
            return False, "No response from API"
        except Exception as e:
            return False, str(e)
    
    def diagnose_error(self, context: dict) -> str:
        """
        Diagnose a migration error and suggest a fix.
        
        Context should include:
        - source_db: Source database type
        - target_db: Target database type
        - table: Table name
        - error: Error message
        - columns: List of column definitions (optional)
        - sample_data: Sample data rows (optional)
        """
        if not self.enabled or not self.api_key:
            return None
        
        prompt = f"""Migration Error Analysis:

Source DB: {context.get('source_db', 'Unknown')}
Target DB: {context.get('target_db', 'Unknown')}
Table: {context.get('table', 'Unknown')}

Error: {context.get('error', 'Unknown error')}

"""
        if context.get('columns'):
            prompt += f"Columns: {context['columns'][:10]}\n"  # Limit columns
        
        if context.get('sample_data'):
            prompt += f"Sample data (first row): {context['sample_data'][:1]}\n"
        
        prompt += "\nProvide a brief diagnosis and fix suggestion."
        
        try:
            response = self._call_api(prompt)
            return response
        except Exception as e:
            self.log(f"[AI] Error: {e}")
            return None
    
    def _call_api(self, prompt: str) -> str:
        """Call the AI API based on provider"""
        
        if self.provider == 'Gemini':
            return self._call_gemini(prompt)
        elif self.provider == 'Claude':
            return self._call_claude(prompt)
        elif self.provider == 'OpenAI':
            return self._call_openai(prompt)
        else:
            raise ValueError(f"Unknown provider: {self.provider}")
    
    def _call_gemini(self, prompt: str) -> str:
        """Call Google Gemini API"""
        url = f"{self.PROVIDERS['Gemini']['url']}?key={self.api_key}"
        
        data = {
            "contents": [
                {
                    "parts": [
                        {"text": self.SYSTEM_PROMPT + "\n\n" + prompt}
                    ]
                }
            ],
            "generationConfig": {
                "maxOutputTokens": 500,
                "temperature": 0.3
            }
        }
        
        req = urllib.request.Request(
            url,
            data=json.dumps(data).encode('utf-8'),
            headers={'Content-Type': 'application/json'}
        )
        
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result['candidates'][0]['content']['parts'][0]['text']
    
    def _call_claude(self, prompt: str) -> str:
        """Call Anthropic Claude API"""
        url = self.PROVIDERS['Claude']['url']
        
        data = {
            "model": self.PROVIDERS['Claude']['model'],
            "max_tokens": 500,
            "system": self.SYSTEM_PROMPT,
            "messages": [
                {"role": "user", "content": prompt}
            ]
        }
        
        req = urllib.request.Request(
            url,
            data=json.dumps(data).encode('utf-8'),
            headers={
                'Content-Type': 'application/json',
                'x-api-key': self.api_key,
                'anthropic-version': '2023-06-01'
            }
        )
        
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result['content'][0]['text']
    
    def _call_openai(self, prompt: str) -> str:
        """Call OpenAI API"""
        url = self.PROVIDERS['OpenAI']['url']
        
        data = {
            "model": self.PROVIDERS['OpenAI']['model'],
            "max_tokens": 500,
            "messages": [
                {"role": "system", "content": self.SYSTEM_PROMPT},
                {"role": "user", "content": prompt}
            ]
        }
        
        req = urllib.request.Request(
            url,
            data=json.dumps(data).encode('utf-8'),
            headers={
                'Content-Type': 'application/json',
                'Authorization': f'Bearer {self.api_key}'
            }
        )
        
        with urllib.request.urlopen(req, timeout=30) as response:
            result = json.loads(response.read().decode('utf-8'))
            return result['choices'][0]['message']['content']
