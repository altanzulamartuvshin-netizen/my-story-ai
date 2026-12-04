import os
import unittest
from unittest.mock import patch
import codespace_security as security

class ForwardedOriginTests(unittest.TestCase):
    def test_proxy_and_cross_origin(self):
        env={'CODESPACES':'true','CODESPACE_NAME':'test-space','GITHUB_CODESPACES_PORT_FORWARDING_DOMAIN':'app.github.dev'}
        with patch.dict(os.environ,env,clear=True):
            base=['localhost:8770','https://localhost:8770','POST','127.0.0.1','1',8770,'same-origin','cors','empty']
            security.guard(*base)
            for index,value in [(0,'evil.example'),(1,'https://evil.example'),(1,'https://localhost:9999'),(4,None),(6,'cross-site'),(6,'same-site'),(6,None),(7,'navigate'),(8,'document')]:
                case=base.copy(); case[index]=value
                with self.subTest(index=index,value=value), self.assertRaises(PermissionError): security.guard(*case)
            canonical=base.copy(); canonical[1]='https://test-space-8770.app.github.dev'; security.guard(*canonical)

if __name__=='__main__': unittest.main()
