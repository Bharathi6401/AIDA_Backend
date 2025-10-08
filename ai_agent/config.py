import os
from pydantic import BaseModel


class Settings(BaseModel):
    db_host: str = os.getenv('DB_HOST', '14.96.233.131')
    db_port: int = int(os.getenv('DB_PORT', '5432'))
    db_name: str = os.getenv('DB_NAME', 'postgres')
    db_user: str = os.getenv('DB_USER', 'postgres')
    db_password: str = os.getenv('DB_PASSWORD', 'SkyrichGanapathy@13')
    
    # service
    host: str = os.getenv('HOST', '0.0.0.0')
    port: int = int(os.getenv('PORT', '8000'))

    # auth
    api_key: str = os.getenv('API_KEY', 'changeme')

    # database table + column mappings (override with env if different)
    users_table: str = os.getenv('USERS_TABLE', 'users_mst')
    col_id: str = os.getenv('COL_ID', 'id')
    col_name: str = os.getenv('COL_NAME', 'username')
    col_email: str = os.getenv('COL_EMAIL', 'email')
    col_role: str = os.getenv('COL_ROLE', 'usertype')
    col_is_active: str = os.getenv('COL_IS_ACTIVE', 'isactive')
    col_created_at: str = os.getenv('COL_CREATED_AT', 'created_at')


settings = Settings()
