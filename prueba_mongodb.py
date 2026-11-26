from pymongo import MongoClient

try:
    cliente = MongoClient("mongodb://localhost:27017", serverSelectionTimeoutMS=5000)

    cliente.admin.command("ping")

    print("Conexión exitosa con MongoDB.")
    print("MongoDB está listo para recibir datos.")

    cliente.close()

except Exception as error:
    print("Error de conexión con MongoDB:")
    print(error)