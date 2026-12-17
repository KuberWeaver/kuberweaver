from app.schemas.users import UserCreate

# Stockage temporaire en mémoire
users = [
    {
        "id": 1,
        "name": "Jean",
        "email": "jean@example.com",
        "age": 25
    },
    {
        "id": 2,
        "name": "Marie",
        "email": "marie@example.com",
        "age": 28
    }
]


def get_all_users():
    return users


def get_user_by_id(user_id: int):
    for user in users:
        if user["id"] == user_id:
            return user

    return None


def create_user(user: UserCreate):
    for existing_user in users:
        if existing_user["email"] == user.email:
            return None

    new_user = {
        "id": max((u["id"] for u in users), default=0) + 1,
        **user.model_dump()
    }

    users.append(new_user)

    return new_user
