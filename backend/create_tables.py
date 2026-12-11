from app.database.connection import Base, engine
from app import models

print("Creating database tables...")

Base.metadata.create_all(bind=engine)

print("SUCCESS: All database tables created!")
