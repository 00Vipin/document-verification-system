"""Start the development server: python run.py"""
import os

from app import create_app

app = create_app()

if __name__ == "__main__":
    # Debug mode is off unless explicitly requested: its console can run code.
    app.run(debug=os.environ.get("FLASK_DEBUG") == "1", port=int(os.environ.get("PORT", 5000)))
