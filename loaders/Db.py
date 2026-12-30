import os
from dotenv import load_dotenv
from sqlalchemy import create_engine

load_dotenv()

def get_engine():
    url = f"postgresql+psycopg://app:{os.environ['DB_PASSWORD']}@localhost:5432/afl"
    return create_engine(url)