import sqlite3
import pandas as pd

conn = sqlite3.connect("chinook.db")

query = """ SELECT Genre.Name, COUNT(Track.TrackId) AS NumCanciones
            FROM Track
            JOIN Genre ON Track.GenreId = Genre.GenreId
            GROUP BY Genre.Name
            HAVING NumCanciones > 100;
"""
resultado = pd.read_sql_query(query, conn)
print(resultado)

conn.close()