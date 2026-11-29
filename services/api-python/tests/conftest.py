"""Configuração comum dos testes.

Todos os testes falam com a mesma app a partir do mesmo IP (``testclient``). Com os
limites reais da firewall, a suite inteira contaria como um só visitante e seria
banida a meio. Os limites da firewall têm testes próprios (test_firewall.py), por
isso aqui ficam tão altos que nunca disparam.

Isto tem de correr antes de ``src.app.firewall`` ser importado, e o pytest carrega
o conftest antes dos módulos de teste.
"""
import os

os.environ.setdefault("FIREWALL_RATE_PER_MINUTE", "1000000")
os.environ.setdefault("FIREWALL_STRIKES_BEFORE_BAN", "1000000")
