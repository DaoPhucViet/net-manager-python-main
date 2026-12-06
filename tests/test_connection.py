from server.database.db import get_connection

conn = get_connection()

if conn:
    print("🎉 Database connected successfully")
else:
    print("💥 Connection failed")