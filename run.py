import os
from app import create_app
app = create_app()

if __name__ == "__main__":
    # Debug mode MATI secara default; aktifkan hanya lokal dengan FLASK_DEBUG=1
    app.run(host="127.0.0.1", port=5000, debug=os.getenv("FLASK_DEBUG", "0") == "1")
