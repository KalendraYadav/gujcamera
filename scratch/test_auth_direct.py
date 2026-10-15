import sys
sys.path.insert(0, '/label-studio/label_studio')
import django
django.setup()
from django.test import RequestFactory
from jwt_auth.auth import TokenAuthenticationPhaseout

rf = RequestFactory()
req = rf.get('/api/projects/', HTTP_AUTHORIZATION='Token 544e3c1c81f26ec92bddab6f62067ce17ed608e0')
auth = TokenAuthenticationPhaseout()
try:
    user_auth = auth.authenticate(req)
    print("Authenticate result:", user_auth)
except Exception as e:
    print("Authenticate raised exception:", type(e), e)
