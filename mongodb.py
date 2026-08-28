from pymongo import MongoClient

connection_string = "mongodb://localhost:27017/"
client = MongoClient(connection_string)
db = client.quiz_backend

users_collection = db.users
quizzes_collection = db.quizzes
questions_collection = db.questions
results_collection = db.results
