from app import create_app
from app.extensions import db
from app.models.department import Department


def ensure_department(name: str, description: str | None = None) -> Department:
    existing: Department | None = Department.query.filter(db.func.lower(Department.name) == name.lower()).first()
    if existing:
        return existing

    dept = Department(name=name, description=description)
    db.session.add(dept)
    db.session.commit()
    return dept


if __name__ == "__main__":
    app = create_app()
    with app.app_context():
        dept = ensure_department("ICT", description="Information and Communication Technology")
        print({"id": dept.id, "name": dept.name})


