# Validação do candidato público — 2026-12-03

**Atualização de 07/12/2026:** os testes Docker/Linux e um ciclo GET real foram
executados posteriormente e estão detalhados em HOMOLOGATION.md. Os limites
abaixo descrevem a etapa inicial de 03/12, não o estado completo atual. O pacote
continua candidato, sem publicação e sem garantia de compatibilidade universal.

## Executado em isolamento

- Windows, Python do runtime local, sem instalar pacotes pip.
- 13 testes unitários/integração offline: números finitos, ausências versus zero,
  XML seguro, histórico com falhas, retenção de snapshot, escala com redução
  atrasada, origem/path restritos, paginação/duplicados, whitelist de dados,
  suplemento, contrato do JSON Grafana, GET/autenticação e proxy de SVG.
- O teste de HTTP executou 40 consultas /cockpit em paralelo com oito workers,
  conferindo JSON e Content-Length, sem EOF. POST foi recusado.
- SVGs recusam acesso sem Bearer token no modo real; as URLs retornadas pelo
  contrato de proxy não carregam o segredo.
- Grafana OSS 12.3.0 portátil, obtido da distribuição oficial; SHA-256 comparado
  com o manifesto do fabricante antes de executar. Banco/logs/plugins separados,
  bind 127.0.0.1:13001. Infinity 4.1.8 do catálogo oficial (Windows/amd64).
- Bridge demo em 127.0.0.1:18081, sem --origin, sem chave UniFi, dados explicitamente
  sintéticos. Nenhuma consulta à UDM real durante a homologação do pacote.
- Dashboard importado na instância descartável. Navegador confirmou oito
  instrumentos, desenho IOP, seleção da porta 4, detalhe com 100 Mb/s e 4.2 W
  sintéticos, RX/TX por porta ausentes como Sem dados, históricos e expansão do
  inventário. Nenhum botão Panel status de erro na conferência final.

## Correções encontradas no teste limpo

- Queries Infinity precisam de url_options.method=GET.
- Epoch em milissegundos exige tipo timestamp_epoch, não timestamp genérico.
- Canvas dessa versão resolve mal data URI em background de campo: o pacote usa
  URLs absolutas pelo proxy do datasource. A URL base do datasource deve apontar
  para a bridge; o UID e a URL Grafana são configuráveis na bridge.
- Enquadramento automático no 12.3.0 requer canvasPanelPanZoom habilitado no
  Grafana; panZoom=false permanece no dashboard para desativar interação interna.
- Links das portas usam /d/${__dashboard.uid}, preservando contexto de tempo,
  equipamento e refresh. Link apenas com ? iria para a raiz nessa versão.

## Limites e gate de publicação

Não foram executados: build/deploy Docker (Docker indisponível neste Windows),
instalação Linux com secrets/CA reais, validação de chave e campos em UDM de
terceiros, autenticação suplementar UniFi OS/Network ou soak prolongado.
Grafana anônimo Viewer foi usado SOMENTE na fixture loopback sintética; não é
recomendação para produção. O pacote não inclui esse ajuste de auth na instalação.

A API oficial pode variar por versão; unidades das taxas devem ser confirmadas
na documentação local. Temperatura e watts reais exigem suplemento autorizado;
o pacote não redistribui credenciais nem faz login legado automaticamente.
O desenho vetorial não replica todas as animações/fotografia do mapa particular.

O pacote é candidato de distribuição, não release de produção universal.
Antes de publicar como estável, executar os testes Docker/Linux e uma instalação
com API de homologação autorizada, resolver digest das imagens, revisar permissões
e versões/patches e aprovar os resultados. Nenhum commit/push/upload público foi
feito nesta etapa. Produção e LAB não foram modificados.

O arquivo ZIP usa allowlist explícita; SHA256SUMS cobre cada arquivo incluído.
Essa verificação e a busca por padrões privados complementam revisão manual,
não são prova matemática de ausência de todos os possíveis dados sensíveis.
