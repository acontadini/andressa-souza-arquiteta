app_name = "andressa_studio"
app_title = "Andressa Souza Arquiteta"
app_publisher = "Andressa Souza Arquiteta"
app_description = "Operação simples e rastreável para escritório de arquitetura"
app_email = "contato@local"
app_license = "Proprietary"
app_version = "1.2.10"

app_include_css = ["/assets/andressa_studio/css/andressa.css"]
app_include_js = ["/assets/andressa_studio/js/andressa_app.js"]

page_js = {
    "andressa-clientes": "andressa_studio/page/andressa_clientes/andressa_clientes.js",
    "andressa-inicio": "andressa_studio/page/andressa_inicio/andressa_inicio.js",
    "andressa-recebimentos": "andressa_studio/page/andressa_recebimentos/andressa_recebimentos.js",
    "andressa-painel-dia": "andressa_studio/page/andressa_painel_dia/andressa_painel_dia.js",
}

home_page = "login"
after_install = "andressa_studio.setup.provision.after_install"
after_migrate = "andressa_studio.setup.provision.after_migrate"

scheduler_events = {
    "daily": ["andressa_studio.api.financial.refresh_financial_statuses"]
}

website_route_rules = [
    {"from_route": "/aceite-proposta", "to_route": "aceite-proposta"}
]

jinja = {
    "methods": [
        "andressa_studio.proposal_print.build_proposal_context",
        "andressa_studio.contract_print.build_contract_context",
    ]
}
