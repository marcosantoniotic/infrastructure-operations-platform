# IOP · UniFi API Dashboard — RC2

Pacote público de referência para Grafana, com coletor GET independente, bridge,
instrumentos SVG, mapa vetorial original e assinatura **IOP — Infrastructure
Operations Platform**. Release candidate, não certificação de produção universal.

## Download e instalação

1. Baixe [iop-unifi-api-rc2.zip](iop-unifi-api-rc2.zip) e seu
   [SHA-256](iop-unifi-api-rc2.zip.sha256).
2. Confira o hash antes de extrair. No Linux: `sha256sum -c iop-unifi-api-rc2.zip.sha256`.
   No PowerShell: `Get-FileHash ./iop-unifi-api-rc2.zip -Algorithm SHA256`.
3. Depois de extrair, entre em `iop-unifi-api` e confira os membros com
   `sha256sum -c SHA256SUMS` no Linux.
4. Siga o [README completo](../../package/README.md). Comece pela demonstração
   sintética, sem chave. Só depois configure sua instância separada.

Não reutilize credenciais de exemplos, não exponha a bridge na Internet e não
importe sobre um dashboard existente. Chaves ficam no servidor, fora do Git.
Temperatura e watts PoE não são prometidos por toda versão da API: campos
ausentes ficam desconhecidos, sem zeros inventados.

## Layouts e marca

- `dashboard.json`: quatro instrumentos por linha.
- `dashboard.compact.json`: dois por linha; em 600 px o Grafana empilha em uma.
- Títulos curtos e descrições no ícone de informação; instrumentos e consultas
  iguais nos dois JSONs. São alternativas de importação, não troca automática.
- Assinatura IOP, link de atribuição e desenho vetorial originais, sem tracking.
  Nenhuma foto do fabricante, dado de produção ou screenshot privado no pacote.

## Validação e limites

15 testes no Windows e Docker Linux/amd64; navegador em 1440, 900 e 600 px.
Proxy autenticado, XML dos dez SVGs, 40 leituras concorrentes sem EOF e
persistência de estado após restart da fixture. O ciclo GET real anterior foi
limitado; não foi repetido para a alteração de layout RC2.

Veja [HOMOLOGATION.md](../../package/HOMOLOGATION.md),
[VERSIONS.json](../../package/VERSIONS.json) e
[a conferência pré-publicação](PUBLICATION-CHECK.json). Os documentos dentro do
ZIP são o registro congelado antes da publicação; suas frases "não publicado"
descrevem aquele momento. O ZIP validado não foi modificado para alterar isso.
Não homologados: toda matriz de consoles, ARM, soak prolongado e análise completa
de CVEs. Digests fixos são referências de reprodução, não garantia de segurança.

## Integridade e rollback

[SOURCE-SHA256SUMS](SOURCE-SHA256SUMS) confere fontes do pacote relativas à pasta
`docs/templates/unifi-api`. O manifesto interno confere cada membro do ZIP.
Nenhum segredo, snapshot, banco, runbook privado ou arquivo operacional foi incluído.
O scanner de indicadores é uma conferência limitada, não prova matemática de
ausência de qualquer informação sensível.

Use pasta/UID novos. Para desfazer uma instalação própria, remova apenas essa
cópia ou restaure seu JSON anterior, preservando alterações posteriores. Não
restaure volumes/bancos nem exclua datasources compartilhados por causa do template.

Código/documentação: [Apache-2.0](../../package/LICENSE),
[avisos e atribuição](../../package/NOTICE). UniFi, Ubiquiti e Grafana são marcas
dos titulares; não há afiliação ou endosso oficial.
