# 🏥 Sistema de Laudos Radiológicos

Sistema completo de gestão de laudos radiológicos desenvolvido com Python e Streamlit, utilizando Supabase como backend e seguindo as diretrizes da LGPD.

## ✨ Funcionalidades Implementadas

### ✅ **Para Radiologistas**
- ✅ Upload de múltiplas imagens por exame (JPEG, PNG)
- ✅ Compressão automática de imagens
- ✅ Criação de solicitações de laudo
- ✅ Visualização do status dos exames
- ✅ Download de laudos finalizados em PDF
- ✅ Gestão de dados pessoais (LGPD)
- ✅ Validação de CPF

### ✅ **Para Médicos Radiologistas**
- ✅ Visualização da fila de exames pendentes
- ✅ Visualizador de imagens integrado
- ✅ Editor de laudos com templates
- ✅ Histórico de laudos realizados
- ✅ Download de laudos em PDF
- ✅ Sistema de rascunhos

### ✅ **Para Administradores**
- ✅ Dashboard de auditoria completo
- ✅ Relatórios de conformidade LGPD
- ✅ Monitoramento do sistema

### ✅ **Sistema de Autenticação**
- ✅ Login seguro
- ✅ Cadastro de usuários
- ✅ Recuperação de senha
- ✅ Gestão de perfis (Radiologista, Médico, Admin)

### ✅ **Conformidade LGPD**
- ✅ Consentimento obrigatório
- ✅ Exportação de dados pessoais
- ✅ Exclusão de conta
- ✅ Auditoria completa
- ✅ Mascaramento de dados sensíveis

## 🛠️ Tecnologias

- **Frontend/Backend**: Streamlit
- **Banco de Dados**: Supabase PostgreSQL
- **Storage**: Supabase Storage
- **Autenticação**: Supabase Auth
- **Processamento de Imagens**: Pillow
- **Análise de Dados**: Pandas
- **Geração de PDF**: ReportLab

## 📋 Pré-requisitos

- Python 3.8+
- Conta no Supabase (gratuita)
- Git

## 🚀 Instalação

### 1. Clone o repositório
```bash
git clone <url-do-repositorio>
cd sistema-laudos
```

### 2. Instale as dependências
```bash
pip install -r requirements.txt
```

### 3. Configure o Supabase

1. Crie um projeto no [Supabase](https://supabase.com)
2. Execute o script SQL em `database_schema.sql` no SQL Editor do Supabase
3. Configure o Storage:
   - Crie um bucket chamado `exam-images`
   - Configure as políticas de acesso conforme o schema

### 4. Configure as variáveis de ambiente

Crie um arquivo `.streamlit/secrets.toml`:
```toml
[default]
SUPABASE_URL = "sua-url-do-supabase"
SUPABASE_KEY = "sua-chave-publica-do-supabase"
```

### 5. Execute a aplicação
```bash
streamlit run app.py
```

## 📁 Estrutura do Projeto

```
sistema-laudos/
├── app.py                      # Arquivo principal
├── requirements.txt            # Dependências Python
├── database_schema.sql         # Schema do banco de dados
├── config.toml                 # Configurações do Streamlit
├── secrets.toml.example        # Exemplo de configuração
├── README.md                   # Este arquivo
├── pages/                      # Páginas da aplicação
│   ├── __init__.py
│   ├── login.py               # Página de login
│   ├── signup.py              # Página de cadastro
│   ├── password_recovery.py   # Recuperação de senha
│   ├── authenticated_app.py   # App autenticado
│   ├── dashboard_radiologista.py
│   ├── dashboard_medico.py
│   ├── lgpd_data_page.py
│   └── audit_dashboard.py
└── utils/                     # Utilitários
    ├── __init__.py
    ├── audit_logger.py        # Sistema de auditoria
    ├── image_processing.py    # Processamento de imagens
    ├── data_utils.py          # Utilitários de dados
    ├── supabase_client.py     # Cliente Supabase
    └── pdf_generator.py       # Geração de PDF
```

## 🔐 Conformidade LGPD

O sistema implementa todos os princípios da LGPD:

- **Consentimento**: Registro obrigatório no cadastro
- **Finalidade**: Campo de justificativa clínica
- **Minimização**: Coleta apenas dados essenciais
- **Transparência**: Política de privacidade completa
- **Segurança**: Criptografia e RLS
- **Direito de Acesso**: Exportação de dados
- **Direito ao Esquecimento**: Exclusão de conta
- **Auditoria**: Logs completos de todas as operações

## 📊 Sistema de Auditoria

Todos os eventos são registrados:
- Login/Logout
- Upload de exames
- Criação/edição de laudos
- Visualização de dados
- Exportação de dados
- Exclusão de conta
- Download de PDFs

## 🔧 Configuração Avançada

### Storage Inteligente
- Limite configurável (padrão: 1GB)
- Compressão automática de imagens
- Rotação automática de arquivos antigos

### Políticas de Retenção
- Exames pendentes: retenção infinita
- Exames concluídos: 60 dias no storage ativo
- Logs de auditoria: 5 anos

## 🚀 Deploy

### Streamlit Community Cloud
1. Faça push do código para um repositório GitHub
2. Conecte sua conta no [Streamlit Cloud](https://streamlit.io/cloud)
3. Configure as secrets no painel do Streamlit Cloud
4. Deploy automático

### Docker (Opcional)
```dockerfile
FROM python:3.9-slim

WORKDIR /app
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY . .

EXPOSE 8501

CMD ["streamlit", "run", "app.py", "--server.port=8501", "--server.address=0.0.0.0"]
```

## 🧪 Testes

Para testar o sistema:

1. Crie usuários de teste com diferentes perfis
2. Teste o fluxo completo: upload → laudagem → download
3. Verifique os logs de auditoria
4. Teste as funcionalidades LGPD

## 📞 Suporte

Para dúvidas ou problemas:
- Abra uma issue no GitHub
- Consulte a documentação do Supabase
- Verifique os logs de auditoria para debugging

## 📄 Licença

Este projeto está licenciado sob a MIT License - veja o arquivo LICENSE para detalhes.

## 🤝 Contribuição

1. Fork o projeto
2. Crie uma branch para sua feature (`git checkout -b feature/AmazingFeature`)
3. Commit suas mudanças (`git commit -m 'Add some AmazingFeature'`)
4. Push para a branch (`git push origin feature/AmazingFeature`)
5. Abra um Pull Request

## 📈 Roadmap

- [ ] Integração com PACS
- [ ] Suporte a DICOM nativo
- [ ] App mobile
- [ ] Relatórios avançados
- [ ] Integração com sistemas hospitalares
- [ ] API REST para integrações
- [ ] Sistema de backup para Google Drive
- [ ] Dashboard administrativo completo
- [ ] Gestão de usuários avançada

## 🔄 Changelog

### v1.0.0 (Atual)
- ✅ Sistema de autenticação completo
- ✅ Upload e compressão de imagens
- ✅ Editor de laudos com templates
- ✅ Geração de PDF
- ✅ Conformidade LGPD
- ✅ Sistema de auditoria
- ✅ Dashboard de administração
- ✅ Validação de CPF
- ✅ Recuperação de senha
