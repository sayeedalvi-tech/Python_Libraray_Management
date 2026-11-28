"""Create the MySQL database if it does not exist."""
import sys, os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..')))

import pymysql
from dotenv import load_dotenv

load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

host = os.environ.get('DB_HOST', 'localhost')
port = int(os.environ.get('DB_PORT', '3306'))
user = os.environ.get('DB_USER', 'root')
password = os.environ.get('DB_PASSWORD', '')
db_name = os.environ.get('DB_NAME', 'library_analytics_db')

conn = pymysql.connect(host=host, port=port, user=user, password=password)
cur = conn.cursor()
cur.execute(
    f"CREATE DATABASE IF NOT EXISTS `{db_name}` "
    "CHARACTER SET utf8mb4 COLLATE utf8mb4_unicode_ci"
)
cur.execute(f"SHOW DATABASES LIKE %s", (db_name,))
row = cur.fetchone()
conn.close()
print(f"Database '{db_name}' ready: {row}")
