"""Flask entry point for development server and CLI commands."""
from app import create_app

app = create_app()

if __name__ == '__main__':
    # Development server only — use a WSGI server in production
    app.run(host='127.0.0.1', port=5000, debug=True)
