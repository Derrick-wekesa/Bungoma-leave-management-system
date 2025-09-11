from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from app.models import user,role,department
from app.services.auth_service import get_password_hash
