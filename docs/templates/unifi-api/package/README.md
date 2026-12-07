# IOP · UniFi API — pacote público independente

Bridge HTTP, coletor GET, instrumentos SVG originais, mapa vetorial e dashboard
Grafana. **Candidato a divulgação**, sem fotos do fabricante, dados operacionais
ou credenciais. Não altera nenhuma instalação existente. Apache-2.0 / NOTICE.

## O que está incluído

- Uptime, idade da amostra, CPU/memória segmentados, RX/TX com ponteiros e escala
  automática (expande imediatamente; reduz após 120 s sem precisar da escala maior).
- Histórico discreto; falhas registram lacunas, nunca zeros inventados.
- Termômetro e medidor PoE, quando há suplemento local explícito e recente.
- UDM vetorial original IOP, portas selecionáveis, tabela de portas, inventário,
  histórico e marca IOP sem tracking. O desenho não é a fotografia de produção.
- Coleta oficial paginada, HTTPS validado, GET apenas, sem redirects ou proxy
  herdado. 401/403 suspendem a coleta até reinício manual; falhas usam backoff.
- Nenhum IP, MAC ou nome de cliente é exportado. Nomes de equipamentos do ambiente
  instalado serão exibidos localmente: não exponha a bridge na Internet.

## Demonstração isolada (sem Docker, sem chave, sem rede externa)

Python 3.12 ou posterior; nenhuma biblioteca pip necessária:

```sh
python -m unittest -v test_app
python build_dashboard.py
python app.py --demo --state ./state/demo.json
```

Abra http://127.0.0.1:18081. A página e todos os dados são **sintéticos**. O modo
demo recusa origem e bind externo; não tenta autenticar em nenhum equipamento.
Encerre com Ctrl+C. O diretório state pode ser descartado apenas se for sua demo.

## Instalação real — instância separada

1. Use diretório novo. Copie env.example para .env; configure origem HTTPS da sua
   console e UUID do site obtido na documentação/API local. Não use unifi.ui.com
   como origem sem verificar suporte: este coletor usa API local Network.
2. Disponibilize chave existente com a menor permissão suportada, em
   secrets/unifi.key, e token aleatório de pelo menos 32 caracteres em
   secrets/bridge.token. Não coloque os segredos no .env ou Git. No Linux, faça
   os arquivos legíveis somente pelo UID 10001 que executará o container.
   Compose secrets baseados em arquivos dependem das permissões do host.
3. Confira a documentação local da sua versão: os endpoints esperados são
   /proxy/network/integration/v1/sites/{siteId}/devices, detalhes e
   /statistics/latest, e /clients. Campos ausentes permanecem desconhecidos.
   A compatibilidade online precisa ser verificada na sua versão da Network.
4. O Dockerfile fixa o índice da imagem Python por digest; VERSIONS.json registra
   o manifesto linux/amd64 e as versões testadas. Confira correções e advisories
   antes de produção: fixar digest não garante ausência de vulnerabilidades.
   Outras arquiteturas precisam de homologação própria. Execute docker compose
   config e build num ambiente de homologação antes de docker compose up -d.
5. A publicação de porta é somente loopback. Se Grafana estiver em outro
   container, conecte ambos a uma rede privada dedicada; use http://bridge:8080.
   Não use localhost dentro do Grafana para alcançar outro container. Não
   publique a porta em 0.0.0.0. Use TLS na comunicação que sair do host isolado.
6. Para CA privada, monte seu bundle e acrescente --ca-file /caminho/ca.pem.
   Não desative verificação TLS. Nenhuma credencial é impressa em logs.
7. Sem Docker, use app.py com --origin, --site-id, --key-file, --token-file,
   --ca-file se necessário, --bind e --state apropriados; execute como usuário
   dedicado com permissões apenas no estado e nos seus segredos.

O healthcheck prova processo HTTP vivo, não sucesso de coleta. Confira a idade,
estado do snapshot e os erros nos instrumentos. Estado/histórico ficam no volume
state, no máximo 24h/2880 ciclos; isso não substitui backup ou TSDB.

## Grafana

Use um Grafana de homologação separado, com Canvas e Infinity 4.1.8 como referência
de integração. Verifique compatibilidade/segurança da versão antes de produção.
Escolha **um** layout ao importar: `dashboard.json` tem quatro instrumentos por
linha; `dashboard.compact.json` tem dois, indicado para janelas laterais. São
alternativas explícitas de importação, não uma troca automática por JavaScript.
Abaixo do breakpoint móvel nativo do Grafana, os cartões empilham em uma coluna.
Títulos curtos mantêm a explicação completa no ícone de informação. Consultas,
instrumentos, seleção de portas e assinatura IOP são iguais nas duas alternativas.
Validação visual: 1440 px (padrão), 900 px (compacto, duas colunas) e 600 px
(compacto, uma coluna), em fixture sintética; não certifica todo dispositivo.
Importe a alternativa escolhida e selecione Infinity e a URL interna da bridge.
Configure também a URL base do datasource como essa mesma URL da bridge
(não deixe vazia): ela será usada pelo proxy para carregar os SVGs.
Use UID iop-unifi-public no datasource, ou informe o UID escolhido à bridge
com --image-proxy-uid / INFINITY_UID. Informe a URL pública do seu Grafana em
--grafana-url / GRAFANA_URL, incluindo subpath se houver. O browser carrega SVGs
pelo proxy autenticado do próprio Grafana; o token não vai na URL da imagem.
O exemplo datasource.example.yaml demonstra provisioning sem segredos literais.

No Grafana 12.3.0, habilite o recurso Canvas para ajuste automático:

```ini
[feature_toggles]
enable = canvasPanelPanZoom
```

Esse recurso habilita o motor de enquadramento, mas o JSON mantém panZoom=false:
arraste/zoom internos ficam desativados. Verifique a disponibilidade do toggle
na sua versão. Não aplique esta configuração num Grafana existente sem revisão.
Configure Bearer token no **secure header Authorization do datasource**, nunca
no JSON do dashboard. Restrinja allowed hosts à bridge e o datasource à audiência
necessária. Não habilite HTML não sanitizado ou anonymous admin.

O painel 10 consulta /cockpit uma vez; os demais Canvas compartilham seu resultado
pelo datasource Dashboard nativo. Não transforme de volta em oito consultas.
O campo device vazio seleciona o primeiro equipamento; preencha o UUID desejado
consultando /devices via datasource autorizado. O seletor port permite 1–11 no
desenho UDM-SE. Outros modelos exigem geometria própria; tabela lista as portas
reportadas. No Canvas testado, clique na porta e depois no link "Selecionar porta"
do popup para atualizar a variável pela URL; não é seleção instantânea de um clique.
Valide o comportamento na sua versão do Grafana (não há JavaScript customizado).

## Fontes complementares — explícitas, não automáticas

A API oficial usada não garante temperatura, watts PoE e RX/TX por porta.
O pacote **não faz login legado nem cria privilégios automaticamente**. Aceita
--supplement-file com JSON produzido pelo seu adaptador autorizado de UniFi OS /
Network local. Esse arquivo não pode conter cookies/senhas e deve ser privado:

```json
{
  "collectedAt": 0,
  "devices": {
    "00000000-0000-0000-0000-000000000001": {
      "temperatureC": 52.5,
      "poeWatts": 24.2,
      "source": "Adaptador local autorizado",
      "ports": {"1": {"poeWatts": 4.1, "rxBps": 1000, "txBps": 2000}}
    }
  }
}
```

collectedAt deve ser epoch atual; acima usa 0 propositalmente, sendo rejeitado
por obsolescência. Só suplementos com idade máxima de 90 s são aceitos.
API oficial e suplemento têm origem separada nos instrumentos. PoE habilitado
não é potência entregue; ausências não são preenchidas com zero. O contrato de
taxa dos campos normalizados é bit/s: confirme unidades do endpoint da sua versão
antes de conectar um adaptador; não aplique multiplicação por oito por suposição.

## Segurança, privacidade e marca

Endpoints autenticados: /cockpit, /devices, /ports, /history, /topology; somente
GET. /healthz não contém dados. O modo demo disponibiliza página HTML adicional
apenas em loopback. Não há download tracking, código remoto ou analytics.

O nome IOP e o link do projeto ficam no dashboard e no próprio desenho. A
assinatura SVG está em assets/iop-signature.svg no ZIP (../assets no checkout).
Não bloqueia remoção e não
identifica visitantes. Marcas UniFi/Ubiquiti/Grafana não indicam endosso.

## Testes, limites e rollback

Consulte VALIDATION.md para resultados **realmente executados**, sem confundir
teste offline com teste de hardware ou deploy Docker/Grafana completo.
HOMOLOGATION.md complementa o registro com os testes Docker/Linux e GET real de
07/12/2026; VERSIONS.json fixa as referências verificadas. O Grafana de homologação
usou dados sintéticos e Viewer em loopback via SSH; isso não é configuração para
expor a bridge ou dados reais anonimamente.
Teste primeiro com demo e com seu equipamento de homologação; não instale sobre
um coletor existente. Este pacote é uma implementação pública limpa e não uma
cópia byte a byte do runtime particular.

Antes de atualizar, arquive código, JSON, Compose e snapshot e calcule SHA-256.
Não copie segredos para arquivos de divulgação. Para rollback, pare somente essa
bridge separada, restaure sua versão/snapshot compatíveis e reimporte seu JSON
anterior em pasta/UID próprios. Preserve alterações posteriores. Não execute
down -v, não remova datasource compartilhado e não restaure o banco inteiro.

## Release

python release.py --output /caminho/fora-do-repositorio/iop-unifi-api.zip

O script inclui somente arquivos públicos enumerados, gera SHA256SUMS e valida
assinaturas do arquivo ZIP. Nenhum commit/push/publicação remota é automático.
Antes de publicar, confira as limitações de VALIDATION.md e revise a documentação.

Fontes: https://developer.ui.com/network e
https://grafana.com/docs/grafana/latest/visualizations/panels-visualizations/query-transform-data/share-query/
