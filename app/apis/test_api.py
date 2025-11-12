from flask_restx import Namespace, Resource

test_ns = Namespace('test', description='Testing and health endpoints')

@test_ns.route('/')
class TestIndex(Resource):
    def get(self):
        return {'status': 'Backend is running'}, 200

@test_ns.route('/ping')
class TestPing(Resource):
    def get(self):
        return {'pong': True}, 200
