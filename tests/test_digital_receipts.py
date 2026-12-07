import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.testclient import TestClient
from app.API import digital_router as m

class DigitalReceiptTests(unittest.TestCase):
    def test_receipt_lifecycle(self):
        with TemporaryDirectory() as tmp, patch.object(m,'DB',Path(tmp)/'tasks.db'), patch.dict('os.environ',{'DATABASE_URL':'','RENDER':''}):
            app=FastAPI()
            app.include_router(m.router)
            @app.middleware('http')
            async def identity(request: Request, call_next):
                request.state.account={'user_id':request.headers.get('x-test-user','1'),'age_group':'adult'}
                return await call_next(request)
            c=TestClient(app)
            base='/action/digital/tasks'
            tid=c.post(base,json={'objetivo':'Consultar evento','url':'https://example.org'}).json()['id']
            path=base+'/'+tid
            self.assertEqual(c.get(path+'/receipt').status_code,404)
            self.assertEqual(c.post(path+'/inspect',json={'confirmar':False}).status_code,400)
            with patch('app.services.navegacao_segura.consultar_pagina',return_value={'status_http':200,'texto':'exemplo'}):
                r=c.post(path+'/inspect',json={'confirmar':True})
            self.assertEqual(r.status_code,200,r.text)
            self.assertFalse(r.json()['envio_externo'])
            digest=r.json()['comprovante']['digest']
            self.assertEqual(len(digest),64)
            self.assertEqual(c.get(path+'/receipt').json()['digest'],digest)
            self.assertEqual(c.get(path+'/receipt',headers={'x-test-user':'2'}).status_code,404)
            self.assertEqual(c.delete(path).status_code,200)
            self.assertEqual(c.get(path+'/receipt').status_code,404)
