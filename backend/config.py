import os
from dotenv import load_dotenv

load_dotenv()
DATABASE_URL = os.environ["DATABASE_URL"]
JWT_SECRET = os.environ["JWT_SECRET"]
FRONTEND_URL = os.getenv("FRONTEND_URL", "http://localhost:5173")
GITHUB_CLIENT_ID = os.environ["GITHUB_CLIENT_ID"]
GITHUB_CLIENT_SECRET = os.environ["GITHUB_CLIENT_SECRET"]
ENCRYPTION_KEY = os.environ["ENCRYPTION_KEY"]
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:8000")