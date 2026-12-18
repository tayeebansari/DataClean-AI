from app import create_app
from app.web import socketio
socketio.run(create_app(), port=5000, allow_unsafe_werkzeug=True)
