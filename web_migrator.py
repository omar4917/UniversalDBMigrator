"""
Web Migrator Module
Scans website code for database configurations and auto-updates them
to connect to a newly migrated database.

Supported frameworks:
- Laravel/PHP (.env files)
- WordPress (wp-config.php)
- Django (settings.py)
- Flask (config.py)
- Node.js (ormconfig.json, prisma, etc.)
"""

import os
import re
import zipfile
import shutil
from datetime import datetime


class WebMigrator:
    """Handles website code scanning and DB config updates"""
    
    # Config file patterns to look for
    CONFIG_PATTERNS = {
        'laravel': ['.env', '.env.example', '.env.production', '.env.staging'],
        'wordpress': ['wp-config.php'],
        'django': ['settings.py', 'settings/base.py', 'settings/production.py'],
        'flask': ['config.py', 'instance/config.py'],
        'node': ['ormconfig.json', '.env', 'config/database.js', 'prisma/schema.prisma'],
        'generic': ['database.php', 'db_config.php', 'config/database.php']
    }
    
    # DB connection string patterns by framework
    DB_PATTERNS = {
        'laravel': {
            'DB_CONNECTION': r'^DB_CONNECTION=(.*)$',
            'DB_HOST': r'^DB_HOST=(.*)$',
            'DB_PORT': r'^DB_PORT=(.*)$',
            'DB_DATABASE': r'^DB_DATABASE=(.*)$',
            'DB_USERNAME': r'^DB_USERNAME=(.*)$',
            'DB_PASSWORD': r'^DB_PASSWORD=(.*)$',
        },
        'wordpress': {
            'DB_NAME': r"define\s*\(\s*['\"]DB_NAME['\"]\s*,\s*['\"](.*)['\"]\s*\)",
            'DB_USER': r"define\s*\(\s*['\"]DB_USER['\"]\s*,\s*['\"](.*)['\"]\s*\)",
            'DB_PASSWORD': r"define\s*\(\s*['\"]DB_PASSWORD['\"]\s*,\s*['\"](.*)['\"]\s*\)",
            'DB_HOST': r"define\s*\(\s*['\"]DB_HOST['\"]\s*,\s*['\"](.*)['\"]\s*\)",
        },
        'django': {
            'ENGINE': r"['\"]ENGINE['\"]\s*:\s*['\"]django\.db\.backends\.(\w+)['\"]",
            'NAME': r"['\"]NAME['\"]\s*:\s*['\"](.+?)['\"]",
            'USER': r"['\"]USER['\"]\s*:\s*['\"](.+?)['\"]",
            'PASSWORD': r"['\"]PASSWORD['\"]\s*:\s*['\"](.+?)['\"]",
            'HOST': r"['\"]HOST['\"]\s*:\s*['\"](.+?)['\"]",
            'PORT': r"['\"]PORT['\"]\s*:\s*['\"]?(\d+)['\"]?",
        },
    }
    
    def __init__(self, log_callback=None):
        self.log_callback = log_callback or print
        self.temp_dir = None
        self.detected_framework = None
        self.config_files = []
    
    def log(self, message, level='info'):
        """Log a message"""
        self.log_callback(message, level if level != 'info' else None)
    
    def extract_zip(self, zip_path: str) -> str:
        """Extract ZIP to temp directory"""
        timestamp = datetime.now().strftime('%Y%m%d_%H%M%S')
        self.temp_dir = os.path.join(os.path.dirname(zip_path), f'_web_migrate_{timestamp}')
        
        self.log(f"Extracting to: {self.temp_dir}")
        
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(self.temp_dir)
        
        return self.temp_dir
    
    def detect_framework(self, root_dir: str) -> str:
        """Detect which framework the website uses"""
        self.log("Detecting framework...")
        
        for root, dirs, files in os.walk(root_dir):
            # Skip common non-code directories
            dirs[:] = [d for d in dirs if d not in ['node_modules', 'vendor', '.git', '__pycache__']]
            
            for file in files:
                # Laravel detection
                if file == 'artisan' or file == '.env':
                    # Check if it's Laravel by looking for artisan
                    if 'artisan' in files or os.path.exists(os.path.join(root, 'artisan')):
                        self.detected_framework = 'laravel'
                        self.log(f"[OK] Detected: Laravel/PHP", 'success')
                        return 'laravel'
                
                # WordPress detection
                if file == 'wp-config.php' or file == 'wp-load.php':
                    self.detected_framework = 'wordpress'
                    self.log(f"[OK] Detected: WordPress", 'success')
                    return 'wordpress'
                
                # Django detection
                if file == 'manage.py':
                    self.detected_framework = 'django'
                    self.log(f"[OK] Detected: Django", 'success')
                    return 'django'
                
                # Flask detection
                if file in ['app.py', 'wsgi.py'] and 'flask' in file.lower():
                    self.detected_framework = 'flask'
                    self.log(f"[OK] Detected: Flask", 'success')
                    return 'flask'
                
                # Node.js detection
                if file == 'package.json':
                    self.detected_framework = 'node'
                    self.log(f"[OK] Detected: Node.js", 'success')
                    return 'node'
        
        self.detected_framework = 'generic'
        self.log("[WARN] Could not determine framework, using generic detection")
        return 'generic'
    
    def find_config_files(self, root_dir: str) -> list:
        """Find all database config files"""
        self.log("Searching for config files...")
        config_files = []
        
        framework = self.detected_framework or 'generic'
        patterns = self.CONFIG_PATTERNS.get(framework, []) + self.CONFIG_PATTERNS.get('generic', [])
        
        for root, dirs, files in os.walk(root_dir):
            dirs[:] = [d for d in dirs if d not in ['node_modules', 'vendor', '.git', '__pycache__']]
            
            for file in files:
                if file in patterns or any(p in file for p in patterns):
                    full_path = os.path.join(root, file)
                    config_files.append(full_path)
                    self.log(f"  Found: {os.path.relpath(full_path, root_dir)}")
        
        self.config_files = config_files
        self.log(f"Found {len(config_files)} config files")
        return config_files
    
    def update_laravel_env(self, file_path: str, new_config: dict) -> bool:
        """Update Laravel .env file with new DB config"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            original_content = content
            
            # Map target DB type to Laravel driver
            db_driver_map = {
                'postgresql': 'pgsql',
                'mysql': 'mysql',
                'mariadb': 'mysql',
                'sqlite': 'sqlite',
                'mssql': 'sqlsrv',
                'oracle': 'oracle',
            }
            
            driver = db_driver_map.get(new_config.get('type', '').lower(), 'pgsql')
            
            # Update each config value
            updates = {
                'DB_CONNECTION': driver,
                'DB_HOST': new_config.get('host', '127.0.0.1'),
                'DB_PORT': str(new_config.get('port', '5432')),
                'DB_DATABASE': new_config.get('database', ''),
                'DB_USERNAME': new_config.get('user', ''),
                'DB_PASSWORD': new_config.get('password', ''),
            }
            
            for key, value in updates.items():
                # Try to replace existing (uncommented) key
                pattern = rf'^{key}=.*$'
                if re.search(pattern, content, flags=re.MULTILINE):
                    content = re.sub(pattern, f'{key}={value}', content, flags=re.MULTILINE)
                else:
                    # Try to replace commented key (# DB_KEY=...)
                    commented_pattern = rf'^#\s*{key}=.*$'
                    if re.search(commented_pattern, content, flags=re.MULTILINE):
                        content = re.sub(commented_pattern, f'{key}={value}', content, flags=re.MULTILINE)
                    else:
                        # Key doesn't exist, add it after DB_DATABASE if possible
                        if 'DB_DATABASE=' in content:
                            content = re.sub(
                                r'(DB_DATABASE=.*?)(\r?\n)',
                                rf'\g<1>\g<2>{key}={value}\g<2>',
                                content,
                                count=1
                            )
                        else:
                            # Just append to end of file
                            content += f'\n{key}={value}'
            
            # Write updated content
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return content != original_content
            
        except Exception as e:
            self.log(f"[ERROR] Failed to update {file_path}: {e}", 'error')
            return False
    
    def update_wordpress_config(self, file_path: str, new_config: dict) -> bool:
        """Update WordPress wp-config.php with new DB config"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            original_content = content
            
            updates = {
                'DB_NAME': new_config.get('database', ''),
                'DB_USER': new_config.get('user', ''),
                'DB_PASSWORD': new_config.get('password', ''),
                'DB_HOST': f"{new_config.get('host', 'localhost')}:{new_config.get('port', '5432')}",
            }
            
            for key, value in updates.items():
                pattern = rf"(define\s*\(\s*['\"]){key}(['\"]\s*,\s*['\"]).*?(['\"]\s*\))"
                replacement = rf"\g<1>{key}\g<2>{value}\g<3>"
                content = re.sub(pattern, replacement, content)
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return content != original_content
            
        except Exception as e:
            self.log(f"[ERROR] Failed to update {file_path}: {e}", 'error')
            return False
    
    def update_django_settings(self, file_path: str, new_config: dict) -> bool:
        """Update Django settings.py with new DB config"""
        try:
            with open(file_path, 'r', encoding='utf-8') as f:
                content = f.read()
            
            original_content = content
            
            # Map target DB type to Django backend
            django_backends = {
                'postgresql': 'django.db.backends.postgresql',
                'mysql': 'django.db.backends.mysql',
                'sqlite': 'django.db.backends.sqlite3',
                'oracle': 'django.db.backends.oracle',
            }
            
            backend = django_backends.get(new_config.get('type', '').lower(), 
                                         'django.db.backends.postgresql')
            
            # Update ENGINE
            content = re.sub(
                r"(['\"]ENGINE['\"]\s*:\s*['\"])django\.db\.backends\.\w+(['\"])",
                rf"\g<1>{backend.replace('.', '.')}\g<2>",
                content
            )
            
            # Update other fields
            updates = {
                'NAME': new_config.get('database', ''),
                'USER': new_config.get('user', ''),
                'PASSWORD': new_config.get('password', ''),
                'HOST': new_config.get('host', 'localhost'),
                'PORT': str(new_config.get('port', '5432')),
            }
            
            for key, value in updates.items():
                pattern = rf"(['\"]){key}(['\"]\s*:\s*['\"]).*?(['\"])"
                content = re.sub(pattern, rf"\g<1>{key}\g<2>{value}\g<3>", content)
            
            with open(file_path, 'w', encoding='utf-8') as f:
                f.write(content)
            
            return content != original_content
            
        except Exception as e:
            self.log(f"[ERROR] Failed to update {file_path}: {e}", 'error')
            return False
    
    def update_configs(self, new_config: dict) -> int:
        """Update all found config files with new DB settings"""
        updated_count = 0
        
        for config_file in self.config_files:
            filename = os.path.basename(config_file)
            
            self.log(f"  Updating: {filename}")
            
            if filename == '.env' or filename.startswith('.env'):
                if self.update_laravel_env(config_file, new_config):
                    updated_count += 1
                    self.log(f"    [OK] Updated .env", 'success')
            
            elif filename == 'wp-config.php':
                if self.update_wordpress_config(config_file, new_config):
                    updated_count += 1
                    self.log(f"    [OK] Updated wp-config.php", 'success')
            
            elif 'settings' in filename and filename.endswith('.py'):
                if self.update_django_settings(config_file, new_config):
                    updated_count += 1
                    self.log(f"    [OK] Updated Django settings", 'success')
        
        return updated_count
    
    def create_output_zip(self, output_path: str) -> str:
        """Create output ZIP with modified files"""
        self.log(f"Creating output ZIP: {output_path}")
        
        with zipfile.ZipFile(output_path, 'w', zipfile.ZIP_DEFLATED) as zipf:
            for root, dirs, files in os.walk(self.temp_dir):
                dirs[:] = [d for d in dirs if d not in ['node_modules', '.git']]
                
                for file in files:
                    file_path = os.path.join(root, file)
                    arcname = os.path.relpath(file_path, self.temp_dir)
                    zipf.write(file_path, arcname)
        
        return output_path
    
    def cleanup(self):
        """Remove temp directory"""
        if self.temp_dir and os.path.exists(self.temp_dir):
            try:
                shutil.rmtree(self.temp_dir)
                self.log("Cleaned up temp files")
            except:
                pass
    
    def migrate(self, zip_path: str, new_db_config: dict, output_path: str = None) -> dict:
        """
        Main migration method.
        
        Args:
            zip_path: Path to website ZIP file
            new_db_config: Dict with keys: type, host, port, database, user, password
            output_path: Path for output ZIP (optional)
        
        Returns:
            Dict with results
        """
        results = {
            'success': False,
            'framework': None,
            'configs_found': 0,
            'configs_updated': 0,
            'output_path': None,
            'error': None
        }
        
        try:
            # Extract
            self.extract_zip(zip_path)
            
            # Detect framework
            results['framework'] = self.detect_framework(self.temp_dir)
            
            # Find configs
            self.find_config_files(self.temp_dir)
            results['configs_found'] = len(self.config_files)
            
            if not self.config_files:
                results['error'] = "No database config files found"
                return results
            
            # Update configs
            self.log("\nUpdating database configurations...")
            results['configs_updated'] = self.update_configs(new_db_config)
            
            # Create output ZIP
            if not output_path:
                base = os.path.splitext(zip_path)[0]
                output_path = f"{base}_migrated.zip"
            
            self.create_output_zip(output_path)
            results['output_path'] = output_path
            results['success'] = True
            
            self.log(f"\n[OK] Migration complete! Output: {output_path}", 'success')
            
        except Exception as e:
            results['error'] = str(e)
            self.log(f"[ERROR] {e}", 'error')
        
        finally:
            self.cleanup()
        
        return results
