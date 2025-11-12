from datetime import timedelta
from flask import request, jsonify
import logging
from flask_restx import Namespace, Resource, fields
from flask_jwt_extended import (
    create_access_token, create_refresh_token,
    jwt_required, get_jwt_identity, get_jwt
)

from app.extensions import db, jwt

auth_ns = Namespace('auth', description='Authentication endpoints')

# Models
register_model = auth_ns.model('RegisterRequest', {
    'name': fields.String(required=False),
    'email': fields.String(required=True),
    'password': fields.String(required=True),
    'role': fields.String(required=False, description='employee | admin | hr | clerk | department_head')
})

user_model = auth_ns.model('UserModel', {
    'id': fields.Integer,
    'name': fields.String,
    'email': fields.String,
    'role': fields.String,
})

login_model = auth_ns.model('LoginRequest', {
    'email': fields.String(required=True),
    'password': fields.String(required=True)
})

tokens_model = auth_ns.model('Tokens', {
    'access_token': fields.String,
    'refresh_token': fields.String,
    'user': fields.Nested(user_model)
})

refresh_model = auth_ns.model('RefreshResponse', {
    'access_token': fields.String
})

logout_resp = auth_ns.model('LogoutResponse', {
    'msg': fields.String
})


@auth_ns.route('/register')
class Register(Resource):
    @auth_ns.expect(register_model, validate=True)
    @auth_ns.response(201, 'Created')
    @auth_ns.response(400, 'Bad Request')
    def post(self):
        data = request.get_json()
        if not data or not data.get('email') or not data.get('password'):
            return {'error': 'Missing required fields'}, 400

        from app.models.user import User
        if User.query.filter_by(email=data['email']).first():
            return {'error': 'Email already exists'}, 400

        user = User(
            name=data.get('name'),
            email=data['email'],
            role=data.get('role', 'employee')
        )
        if hasattr(user, 'set_password'):
            user.set_password(data['password'])  # type: ignore[attr-defined]
        else:
            user.password = data['password']
        db.session.add(user)
        db.session.commit()
        return {'msg': 'User registered successfully'}, 201


@auth_ns.route('/login')
class Login(Resource):
    @auth_ns.expect(login_model, validate=True)
    @auth_ns.marshal_with(tokens_model, code=200, description='Tokens and user info')
    @auth_ns.response(400, 'Missing credentials')
    @auth_ns.response(401, 'Invalid credentials')
    def post(self):
        data = request.get_json()
        if not data or not data.get('email') or not data.get('password'):
            logging.warning('Login attempt missing credentials')
            return {'error': 'Missing credentials'}, 400

        from app.models.user import User
        user = User.query.filter_by(email=data['email']).first()
        if not user or not user.check_password(data['password']):
            logging.warning('Invalid login for email=%s', (data.get('email') or '').lower())
            return {'error': 'Invalid credentials'}, 401

        access_token = create_access_token(
            identity={'id': user.id, 'role': user.role},
            expires_delta=timedelta(hours=1)
        )
        refresh_token = create_refresh_token(
            identity={'id': user.id, 'role': user.role}
        )
        logging.info('Login success user_id=%s role=%s email=%s', user.id, user.role, user.email)
        return {
            'access_token': access_token,
            'refresh_token': refresh_token,
            'user': {
                'id': user.id,
                'name': user.name,
                'email': user.email,
                'role': user.role
            }
        }, 200


@auth_ns.route('/logout')
class Logout(Resource):
    @jwt_required()
    @auth_ns.marshal_with(logout_resp, code=200)
    def post(self):
        jti = get_jwt()['jti']
        # Using a simple in-memory blacklist as in routes (for demo). In production use a persistent store.
        from app.routes.auth_routes import jwt_blacklist  # reuse the same set
        jwt_blacklist.add(jti)
        return {'msg': 'User logged out successfully'}, 200


@auth_ns.route('/refresh')
class Refresh(Resource):
    @jwt_required(refresh=True)
    @auth_ns.marshal_with(refresh_model, code=200)
    def post(self):
        identity = get_jwt_identity()
        new_access_token = create_access_token(identity=identity, expires_delta=timedelta(hours=1))
        return {'access_token': new_access_token}, 200


@auth_ns.route('/whoami')
class WhoAmI(Resource):
    @jwt_required()
    def get(self):
        identity = get_jwt_identity()
        logging.info('WhoAmI requested identity=%s', identity)
        return {'identity': identity}, 200

@auth_ns.route('/department_head')
class DepartmentHead(Resource):
    @jwt_required()
    def get(self):
        current_user = get_jwt_identity()
        if isinstance(current_user, dict) and current_user.get('role') == 'department_head':
            return {'msg': 'Welcome, Department Head!'}, 200
        return {'error': 'Access forbidden'}, 403


@auth_ns.route('/me')
class Me(Resource):
    @jwt_required()
    def get(self):
        ident = get_jwt_identity()
        user_id = ident.get('id') if isinstance(ident, dict) else ident
        if not user_id:
            return {'error': 'Unauthorized'}, 401
        try:
            from app.models.user import User
        except Exception as exc:
            return {'error': 'Models not available', 'detail': str(exc)}, 500

        u = User.query.get(user_id)
        if not u:
            return {'error': 'User not found'}, 404

        headed_dept = getattr(u, 'headed_department', None)
        member_dept = getattr(u, 'department', None)
        dept_name = getattr(headed_dept, 'name', None) or getattr(member_dept, 'name', None)
        return {
            'id': u.id,
            'name': u.name,
            'email': u.email,
            'role': u.role,
            'department_id': getattr(u, 'department_id', None),
            'department_name': dept_name,
            'headed_department_id': getattr(headed_dept, 'id', None) if headed_dept else None,
            'headed_department_name': getattr(headed_dept, 'name', None) if headed_dept else None,
        }, 200
