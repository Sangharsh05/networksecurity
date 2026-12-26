from pymongo import MongoClient
uri = "mongodb+srv://sangharshsangharsh2005_db_user:admin123@cluster0.m7q5ues.mongodb.net/"
client = MongoClient(uri)
try:
    client.admin.command("ping")
    print("Connected successfully")
    client.close()

except Exception as e:
    raise Exception(
        "The following error occurred: ", e)
