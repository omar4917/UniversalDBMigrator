"""
Type Mappings Module
Provides data type conversion mappings between different database systems.
"""

# Normalized intermediate types
# All database types are first converted to these intermediate types,
# then converted to the target database type
INTERMEDIATE_TYPES = [
    'INTEGER', 'BIGINT', 'SMALLINT', 'DECIMAL', 'FLOAT', 'DOUBLE',
    'BOOLEAN', 'CHAR', 'VARCHAR', 'TEXT', 'BLOB',
    'DATE', 'TIME', 'DATETIME', 'TIMESTAMP',
    'UUID', 'JSON'
]

# Source database type to intermediate type
TO_INTERMEDIATE = {
    'mssql': {
        # Numeric
        'int': 'INTEGER',
        'bigint': 'BIGINT',
        'smallint': 'SMALLINT',
        'tinyint': 'SMALLINT',
        'bit': 'BOOLEAN',
        'decimal': 'DECIMAL',
        'numeric': 'DECIMAL',
        'money': 'DECIMAL',
        'smallmoney': 'DECIMAL',
        'float': 'DOUBLE',
        'real': 'FLOAT',
        
        # String
        'char': 'CHAR',
        'varchar': 'VARCHAR',
        'text': 'TEXT',
        'nchar': 'CHAR',
        'nvarchar': 'VARCHAR',
        'ntext': 'TEXT',
        
        # Date/Time
        'date': 'DATE',
        'time': 'TIME',
        'datetime': 'DATETIME',
        'datetime2': 'DATETIME',
        'smalldatetime': 'DATETIME',
        'datetimeoffset': 'TIMESTAMP',
        
        # Binary
        'binary': 'BLOB',
        'varbinary': 'BLOB',
        'image': 'BLOB',
        
        # Other
        'uniqueidentifier': 'UUID',
        'xml': 'TEXT',
    },
    
    'postgresql': {
        # Numeric
        'integer': 'INTEGER',
        'int': 'INTEGER',
        'int4': 'INTEGER',
        'bigint': 'BIGINT',
        'int8': 'BIGINT',
        'smallint': 'SMALLINT',
        'int2': 'SMALLINT',
        'decimal': 'DECIMAL',
        'numeric': 'DECIMAL',
        'real': 'FLOAT',
        'float4': 'FLOAT',
        'double precision': 'DOUBLE',
        'float8': 'DOUBLE',
        'boolean': 'BOOLEAN',
        'bool': 'BOOLEAN',
        'serial': 'INTEGER',
        'bigserial': 'BIGINT',
        
        # String
        'character': 'CHAR',
        'char': 'CHAR',
        'character varying': 'VARCHAR',
        'varchar': 'VARCHAR',
        'text': 'TEXT',
        
        # Date/Time
        'date': 'DATE',
        'time': 'TIME',
        'time without time zone': 'TIME',
        'timestamp': 'DATETIME',
        'timestamp without time zone': 'DATETIME',
        'timestamp with time zone': 'TIMESTAMP',
        'timestamptz': 'TIMESTAMP',
        
        # Binary
        'bytea': 'BLOB',
        
        # Other
        'uuid': 'UUID',
        'json': 'JSON',
        'jsonb': 'JSON',
        'xml': 'TEXT',
    },
    
    'mysql': {
        # Numeric
        'int': 'INTEGER',
        'integer': 'INTEGER',
        'bigint': 'BIGINT',
        'smallint': 'SMALLINT',
        'tinyint': 'SMALLINT',
        'mediumint': 'INTEGER',
        'decimal': 'DECIMAL',
        'numeric': 'DECIMAL',
        'float': 'FLOAT',
        'double': 'DOUBLE',
        'bit': 'BOOLEAN',
        
        # String
        'char': 'CHAR',
        'varchar': 'VARCHAR',
        'text': 'TEXT',
        'tinytext': 'TEXT',
        'mediumtext': 'TEXT',
        'longtext': 'TEXT',
        'enum': 'VARCHAR',
        'set': 'VARCHAR',
        
        # Date/Time
        'date': 'DATE',
        'time': 'TIME',
        'datetime': 'DATETIME',
        'timestamp': 'TIMESTAMP',
        'year': 'INTEGER',
        
        # Binary
        'binary': 'BLOB',
        'varbinary': 'BLOB',
        'blob': 'BLOB',
        'tinyblob': 'BLOB',
        'mediumblob': 'BLOB',
        'longblob': 'BLOB',
        
        # Other
        'json': 'JSON',
    },
    
    'mariadb': {
        # Same as MySQL
        'int': 'INTEGER',
        'integer': 'INTEGER',
        'bigint': 'BIGINT',
        'smallint': 'SMALLINT',
        'tinyint': 'SMALLINT',
        'decimal': 'DECIMAL',
        'float': 'FLOAT',
        'double': 'DOUBLE',
        'bit': 'BOOLEAN',
        'char': 'CHAR',
        'varchar': 'VARCHAR',
        'text': 'TEXT',
        'date': 'DATE',
        'time': 'TIME',
        'datetime': 'DATETIME',
        'timestamp': 'TIMESTAMP',
        'blob': 'BLOB',
        'json': 'JSON',
    },
    
    'sqlite': {
        'integer': 'INTEGER',
        'int': 'INTEGER',
        'real': 'DOUBLE',
        'text': 'TEXT',
        'blob': 'BLOB',
        'numeric': 'DECIMAL',
        'boolean': 'BOOLEAN',
    },
    
    'oracle': {
        'number': 'DECIMAL',
        'float': 'DOUBLE',
        'binary_float': 'FLOAT',
        'binary_double': 'DOUBLE',
        'char': 'CHAR',
        'varchar': 'VARCHAR',
        'varchar2': 'VARCHAR',
        'nchar': 'CHAR',
        'nvarchar2': 'VARCHAR',
        'clob': 'TEXT',
        'nclob': 'TEXT',
        'date': 'DATETIME',
        'timestamp': 'TIMESTAMP',
        'blob': 'BLOB',
        'raw': 'BLOB',
        'long raw': 'BLOB',
    },
    
    'mongodb': {
        # MongoDB types (from Python type inference)
        'string': 'TEXT',
        'int': 'INTEGER',
        'long': 'BIGINT',
        'double': 'DOUBLE',
        'bool': 'BOOLEAN',
        'date': 'DATETIME',
        'objectid': 'VARCHAR',
        'array': 'JSON',
        'object': 'JSON',
    },
}

# Intermediate type to target database type
FROM_INTERMEDIATE = {
    'postgresql': {
        'INTEGER': 'INTEGER',
        'BIGINT': 'BIGINT',
        'SMALLINT': 'SMALLINT',
        'DECIMAL': 'NUMERIC',
        'FLOAT': 'REAL',
        'DOUBLE': 'DOUBLE PRECISION',
        'BOOLEAN': 'BOOLEAN',
        'CHAR': 'CHAR',
        'VARCHAR': 'VARCHAR',
        'TEXT': 'TEXT',
        'BLOB': 'BYTEA',
        'DATE': 'DATE',
        'TIME': 'TIME',
        'DATETIME': 'TIMESTAMP',
        'TIMESTAMP': 'TIMESTAMPTZ',
        'UUID': 'UUID',
        'JSON': 'JSONB',
    },
    
    'mssql': {
        'INTEGER': 'INT',
        'BIGINT': 'BIGINT',
        'SMALLINT': 'SMALLINT',
        'DECIMAL': 'DECIMAL(18,6)',
        'FLOAT': 'REAL',
        'DOUBLE': 'FLOAT',
        'BOOLEAN': 'BIT',
        'CHAR': 'NCHAR',
        'VARCHAR': 'NVARCHAR(MAX)',
        'TEXT': 'NVARCHAR(MAX)',
        'BLOB': 'VARBINARY(MAX)',
        'DATE': 'DATE',
        'TIME': 'TIME',
        'DATETIME': 'DATETIME2',
        'TIMESTAMP': 'DATETIMEOFFSET',
        'UUID': 'UNIQUEIDENTIFIER',
        'JSON': 'NVARCHAR(MAX)',
    },
    
    'mysql': {
        'INTEGER': 'INT',
        'BIGINT': 'BIGINT',
        'SMALLINT': 'SMALLINT',
        'DECIMAL': 'DECIMAL(18,6)',
        'FLOAT': 'FLOAT',
        'DOUBLE': 'DOUBLE',
        'BOOLEAN': 'TINYINT(1)',
        'CHAR': 'CHAR',
        'VARCHAR': 'VARCHAR(255)',
        'TEXT': 'LONGTEXT',
        'BLOB': 'LONGBLOB',
        'DATE': 'DATE',
        'TIME': 'TIME',
        'DATETIME': 'DATETIME',
        'TIMESTAMP': 'TIMESTAMP',
        'UUID': 'VARCHAR(36)',
        'JSON': 'JSON',
    },
    
    'mariadb': {
        'INTEGER': 'INT',
        'BIGINT': 'BIGINT',
        'SMALLINT': 'SMALLINT',
        'DECIMAL': 'DECIMAL(18,6)',
        'FLOAT': 'FLOAT',
        'DOUBLE': 'DOUBLE',
        'BOOLEAN': 'TINYINT(1)',
        'CHAR': 'CHAR',
        'VARCHAR': 'VARCHAR(255)',
        'TEXT': 'LONGTEXT',
        'BLOB': 'LONGBLOB',
        'DATE': 'DATE',
        'TIME': 'TIME',
        'DATETIME': 'DATETIME',
        'TIMESTAMP': 'TIMESTAMP',
        'UUID': 'VARCHAR(36)',
        'JSON': 'JSON',
    },
    
    'sqlite': {
        'INTEGER': 'INTEGER',
        'BIGINT': 'INTEGER',
        'SMALLINT': 'INTEGER',
        'DECIMAL': 'REAL',
        'FLOAT': 'REAL',
        'DOUBLE': 'REAL',
        'BOOLEAN': 'INTEGER',
        'CHAR': 'TEXT',
        'VARCHAR': 'TEXT',
        'TEXT': 'TEXT',
        'BLOB': 'BLOB',
        'DATE': 'TEXT',
        'TIME': 'TEXT',
        'DATETIME': 'TEXT',
        'TIMESTAMP': 'TEXT',
        'UUID': 'TEXT',
        'JSON': 'TEXT',
    },
    
    'oracle': {
        'INTEGER': 'NUMBER(10)',
        'BIGINT': 'NUMBER(19)',
        'SMALLINT': 'NUMBER(5)',
        'DECIMAL': 'NUMBER(18,6)',
        'FLOAT': 'BINARY_FLOAT',
        'DOUBLE': 'BINARY_DOUBLE',
        'BOOLEAN': 'NUMBER(1)',
        'CHAR': 'CHAR',
        'VARCHAR': 'VARCHAR2(4000)',
        'TEXT': 'CLOB',
        'BLOB': 'BLOB',
        'DATE': 'DATE',
        'TIME': 'DATE',
        'DATETIME': 'TIMESTAMP',
        'TIMESTAMP': 'TIMESTAMP WITH TIME ZONE',
        'UUID': 'VARCHAR2(36)',
        'JSON': 'CLOB',
    },
    
    'mongodb': {
        # MongoDB doesn't have strict types, these are hints
        'INTEGER': 'int',
        'BIGINT': 'long',
        'SMALLINT': 'int',
        'DECIMAL': 'double',
        'FLOAT': 'double',
        'DOUBLE': 'double',
        'BOOLEAN': 'bool',
        'CHAR': 'string',
        'VARCHAR': 'string',
        'TEXT': 'string',
        'BLOB': 'binData',
        'DATE': 'date',
        'TIME': 'string',
        'DATETIME': 'date',
        'TIMESTAMP': 'date',
        'UUID': 'string',
        'JSON': 'object',
    },
}


def convert_type(source_type: str, source_db: str, target_db: str, 
                 char_length: int = None, precision: int = None, scale: int = None) -> str:
    """
    Convert a data type from source database to target database.
    
    Args:
        source_type: The data type from source database
        source_db: Source database type (e.g., 'mssql', 'postgresql')
        target_db: Target database type
        char_length: Character length for string types
        precision: Numeric precision
        scale: Numeric scale
    
    Returns:
        Equivalent data type for target database
    """
    source_type_lower = source_type.lower().strip()
    source_db_lower = source_db.lower()
    target_db_lower = target_db.lower()
    
    # Get intermediate type
    source_mappings = TO_INTERMEDIATE.get(source_db_lower, {})
    intermediate = source_mappings.get(source_type_lower, 'TEXT')
    
    # Get target type
    target_mappings = FROM_INTERMEDIATE.get(target_db_lower, {})
    target_type = target_mappings.get(intermediate, 'TEXT')
    
    # Handle length/precision for certain types
    if intermediate in ('CHAR', 'VARCHAR') and char_length and char_length > 0:
        if target_db_lower in ('postgresql', 'mysql', 'mariadb', 'oracle'):
            if 'VARCHAR' in target_type or 'CHAR' in target_type:
                base_type = 'VARCHAR' if 'VARCHAR' in target_type else 'CHAR'
                if target_db_lower == 'oracle':
                    base_type = 'VARCHAR2' if 'VARCHAR' in target_type else 'CHAR'
                max_len = min(char_length, 4000) if target_db_lower == 'oracle' else char_length
                target_type = f"{base_type}({max_len})"
    
    if intermediate == 'DECIMAL' and precision:
        s = scale if scale else 0
        if target_db_lower in ('postgresql',):
            target_type = f"NUMERIC({precision},{s})"
        elif target_db_lower in ('mssql', 'mysql', 'mariadb'):
            target_type = f"DECIMAL({precision},{s})"
        elif target_db_lower == 'oracle':
            target_type = f"NUMBER({precision},{s})"
    
    return target_type


def get_all_mappings(source_db: str, target_db: str) -> dict:
    """
    Get complete type mapping dictionary from source to target database.
    """
    source_mappings = TO_INTERMEDIATE.get(source_db.lower(), {})
    target_mappings = FROM_INTERMEDIATE.get(target_db.lower(), {})
    
    result = {}
    for source_type, intermediate in source_mappings.items():
        result[source_type] = target_mappings.get(intermediate, 'TEXT')
    
    return result
