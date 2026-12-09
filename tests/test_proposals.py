"""Testes do gerador de propostas humanizadas."""

from unittest.mock import patch

from bot_99freelas.models.project import Project, ClientProfile
from bot_99freelas.proposals.generator import ProposalGenerator, check_proposal_consistency


def test_proposal_generation():
    generator = ProposalGenerator()
    project = Project(
        id="10",
        url="https://99freelas.com.br/project/10",
        title="Integração de Webhook com Telegram",
        description="Preciso integrar um webhook de pagamentos para disparar mensagem instantânea em grupo do Telegram.",
        category="Backend",
        budget_min=200.0,
        budget_max=350.0,
        client=ClientProfile(name="Carlos")
    )
    proposal = generator.generate(project)

    assert "Olá, Carlos!" in proposal.text
    assert "Integração de Webhook com Telegram" in proposal.text
    assert "Investimento" in proposal.text
    assert "Garantia" in proposal.text
    assert "chat do 99Freelas" in proposal.text
    assert proposal.price > 0
    assert proposal.delivery_days >= 1


def test_check_proposal_consistency_catches_price_and_deadline_mismatch():
    ok, _ = check_proposal_consistency(
        "Oi Ariel, tudo bem? Consigo entregar esse relatório completo em 2 dias úteis, já com 7 dias de suporte pós-entrega. Posso te mandar um exemplo?",
        delivery_days=2,
    )
    assert ok is True

    ok_days, reason_days = check_proposal_consistency(
        "Oi Ariel, tudo bem? Consigo entregar esse relatório completo em até 10 dias, já com 7 dias de suporte pós-entrega.",
        delivery_days=2,
    )
    assert ok_days is False
    assert "10 dias" in reason_days

    ok_price, reason_price = check_proposal_consistency(
        "Oi Ariel, tudo bem? Consigo entregar em 2 dias úteis por R$ 420,00 com 7 dias de suporte.",
        delivery_days=2,
    )
    assert ok_price is False
    assert "R$" in reason_price


def test_proposal_generator_retries_once_when_ai_contradicts_form():
    generator = ProposalGenerator(use_ai=True)
    project = Project(
        id="11",
        url="https://99freelas.com.br/project/11",
        title="QA e Testes de Agente IA",
        description="Preciso de QA e UX para CRM WhatsApp e Telegram com agente IA.",
        category="Web, Mobile e Software",
        budget_min=300.0,
        budget_max=500.0,
        client=ClientProfile(name="Ariel"),
    )
    calls = []

    def fake_gen(**kwargs):
        calls.append(kwargs.get("custom_instruction", ""))
        if len(calls) == 1:
            return (
                "Oi Ariel, tudo bem? Consigo entregar esse relatório completo em até 10 dias por R$ 420,00, "
                "já com 7 dias de suporte. Topa conversarmos no chat?"
            )
        return (
            "Oi Ariel, tudo bem? Como trabalho com agentes de IA em Python e WhatsApp/Telegram, consigo entregar "
            "esse relatório completo no prazo combinado com 7 dias de suporte pós-entrega. Topa conversarmos no chat?"
        )

    with patch("bot_99freelas.intelligence.gemini.gemini_service.is_configured", return_value=True), \
         patch("bot_99freelas.intelligence.gemini.gemini_service.generate_proposal", side_effect=fake_gen):
        proposal = generator.generate(project)

    assert proposal.used_gemini is True
    assert len(calls) == 2
    assert "CORREÇÃO OBRIGATÓRIA" in calls[1]
    assert "R$" not in proposal.text
