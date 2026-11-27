import unittest
from unittest.mock import patch, MagicMock
import requests

# Importa as ferramentas diretamente do módulo agente
from agente import buscar_empresa, consultar_assinatura, incluir_creditos

class TestAgentTools(unittest.TestCase):

    # -------------------------------------------------------------------------
    # Testes para a ferramenta: buscar_empresa
    # -------------------------------------------------------------------------
    @patch('requests.get')
    def test_buscar_empresa_sucesso(self, mock_get):
        # Simula retorno HTTP 200 com dados da empresa
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '{"id": "emp_123", "nome": "TechStore", "segmento": "Varejo"}'
        mock_get.return_value = mock_response

        resultado = buscar_empresa.invoke({"nome": "TechStore"})
        self.assertIn("TechStore", resultado)
        self.assertIn("emp_123", resultado)
        mock_get.assert_called_once()

    @patch('requests.get')
    def test_buscar_empresa_nao_encontrada(self, mock_get):
        # Simula retorno HTTP 404 (empresa não localizada)
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_get.return_value = mock_response

        resultado = buscar_empresa.invoke({"nome": "EmpresaInexistente"})
        self.assertEqual(resultado, "Erro: Nenhuma empresa encontrada com o nome 'EmpresaInexistente'.")

    @patch('requests.get')
    def test_buscar_empresa_erro_conexao(self, mock_get):
        # Simula uma falha física de rede / Timeout
        mock_get.side_effect = requests.exceptions.Timeout("Connection timed out")

        resultado = buscar_empresa.invoke({"nome": "TechStore"})
        self.assertIn("Erro de conexão com o SaaS", resultado)

    # -------------------------------------------------------------------------
    # Testes para a ferramenta: consultar_assinatura
    # -------------------------------------------------------------------------
    @patch('requests.get')
    def test_consultar_assinatura_sucesso(self, mock_get):
        # Simula retorno de assinatura ativa
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '{"assinatura_id": "sub_999", "status": "ativa", "saldo_creditos": 150}'
        mock_get.return_value = mock_response

        resultado = consultar_assinatura.invoke({"empresa_id": "emp_123"})
        self.assertIn("ativa", resultado)
        self.assertIn("sub_999", resultado)

    @patch('requests.get')
    def test_consultar_assinatura_inexistente(self, mock_get):
        # Simula erro 404 para ID não cadastrado
        mock_response = MagicMock()
        mock_response.status_code = 404
        mock_get.return_value = mock_response

        resultado = consultar_assinatura.invoke({"empresa_id": "emp_nula"})
        self.assertEqual(resultado, "Erro: Assinatura não encontrada para o empresa_id 'emp_nula'.")

    # -------------------------------------------------------------------------
    # Testes para a ferramenta: incluir_creditos
    # -------------------------------------------------------------------------
    @patch('requests.post')
    def test_incluir_creditos_sucesso(self, mock_post):
        # Simula inclusão de créditos com sucesso
        mock_response = MagicMock()
        mock_response.status_code = 200
        mock_response.text = '{"status": "sucesso", "novos_creditos": 2000}'
        mock_post.return_value = mock_response

        resultado = incluir_creditos.invoke({"assinatura_id": "sub_999", "quantidade": 2000})
        self.assertIn("sucesso", resultado)
        self.assertIn("2000", resultado)

    def test_incluir_creditos_erro_limite_excedido(self):
        # Valida regra de negócio local: Bloquear mais que 3000 créditos sem chamar a API externa
        resultado = incluir_creditos.invoke({"assinatura_id": "sub_999", "quantidade": 5000})
        self.assertIn("Erro: Operação recusada", resultado)
        self.assertIn("viola as regras de negócio", resultado)

    def test_incluir_creditos_erro_quantidade_negativa(self):
        # Valida regra de negócio local: Bloquear valores negativos
        resultado = incluir_creditos.invoke({"assinatura_id": "sub_999", "quantidade": -50})
        self.assertIn("Erro: Operação recusada", resultado)

if __name__ == '__main__':
    unittest.main(argv=['first-arg-is-ignored'], exit=False)
