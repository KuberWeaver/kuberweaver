from fastapi import APIRouter, HTTPException, status
from app.schemas.users import UserCreate, UserResponse
from app.services import users as user_service

router = APIRouter(
    prefix="/users",
    tags=["Users"]
)


@router.get("/", response_model=list[UserResponse])
def get_users():
    return user_service.get_all_users()


@router.get("/{user_id}", response_model=UserResponse)
def get_user(user_id: int):
    user = user_service.get_user_by_id(user_id)

    if user is None:
        raise HTTPException(
            status_code=404,
            detail="Utilisateur introuvable"
        )

    return user


@router.post(
    "/",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED
)
def create_user(user: UserCreate):
    new_user = user_service.create_user(user)

    if new_user is None:
        raise HTTPException(
            status_code=409,
            detail="Cette adresse email existe déjà"
        )

    return new_user
