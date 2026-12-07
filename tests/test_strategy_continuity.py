import unittest
from unittest.mock import patch
from tempfile import TemporaryDirectory
from pathlib import Path
from app.triad import persistencia as p
from app.services.model_budget import planned_models

class StrategyTests(unittest.TestCase):
    def test_models_order_and_cap(self):
        self.assertEqual(planned_models(['a','b','a','c'],2),['a','b'])
        self.assertEqual(planned_models(['a','b'],''),['a','b'])
        for bad in ('0','-1','invalid','101'):
            with self.assertRaises(ValueError): planned_models(['a'],bad)
    def test_persistent_account_session(self):
        with TemporaryDirectory() as folder, patch.object(p,'DB_PATH',Path(folder)/'memory.db'), patch.dict('os.environ',{'DATABASE_URL':''}):
            p.inicializar()
            p.salvar(1,'device-session',[{'role':'user','content':'Pitu'}])
            self.assertEqual(p.carregar(1,'device-session')[0]['content'],'Pitu')
            self.assertIsNone(p.carregar(2,'device-session'))
            self.assertFalse(p.excluir(2,'device-session'))
            self.assertTrue(p.excluir(1,'device-session'))
    def test_catalog_no_automatic_execution(self):
        from app.core.commercial_catalog import catalog
        data=catalog({'conversa':{'estado':'teste_real_bem_sucedido'},'planejamento':{'estado':'teste_real_bem_sucedido'}},'planejamento')
        entry=data[0]
        self.assertTrue(entry['aprovado_na_configuracao'])
        self.assertTrue(entry['capacidades_verificadas'])
        self.assertFalse(entry['disponivel_para_execucao'])
    def test_facts_isolate_accounts(self):
        from app.services.memoria_episodica import responder_fato
        with TemporaryDirectory() as folder, patch.object(p,'DB_PATH',Path(folder)/'memory.db'), patch.dict('os.environ',{'DATABASE_URL':''}):
            responder_fato(1,'Guarde o fato fornecedor: Aurora')
            responder_fato(1,'Corrija o fato fornecedor: Horizonte')
            self.assertIn('Horizonte',responder_fato(1,'Qual é o fato fornecedor?'))
            self.assertIn('Ainda não há',responder_fato(2,'Qual é o fato fornecedor?'))
