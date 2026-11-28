"""Kill all active MySQL connections to the test database."""
import pymysql
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from dotenv import load_dotenv
load_dotenv(os.path.join(os.path.dirname(__file__), '..', '.env'))

host = os.environ.get('DB_HOST', 'localhost')
port = int(os.environ.get('DB_PORT', '3306'))
user = os.environ.get('DB_USER', 'root')
pw   = os.environ.get('DB_PASSWORD', '')
test_db = 'library_analytics_test'

conn = pymysql.connect(host=host, port=port, user=user, password=pw)
cur = conn.cursor()
cur.execute(
    "SELECT ID, USER, HOST, DB, COMMAND, TIME "
    "FROM INFORMATION_SCHEMA.PROCESSLIST "
    "WHERE DB = %s",
    (test_db,)
)
rows = cur.fetchall()
print(f"Active connections to '{test_db}': {len(rows)}")
killed = 0
for row in rows:
    pid, u, h, db, cmd, t = row
    print(f"  PID={pid} user={u} host={h} cmd={cmd} time={t}s")
    try:
        cur.execute(f"KILL {pid}")
        print(f"  → killed")
        killed += 1
    except Exception as e:
        print(f"  → could not kill: {e}")
conn.commit()
conn.close()
print(f"Killed {killed} connection(s).")
