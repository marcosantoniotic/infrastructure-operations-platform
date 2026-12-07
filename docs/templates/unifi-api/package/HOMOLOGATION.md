# Homologação Docker/Linux e API real — atualização 2026-12-07

Status: **candidato homologado no escopo abaixo, ainda não publicado**.
O registro histórico de 04/12 está preservado ao final. Não confundir esta
validação limitada com certificação de todas as consoles, versões ou arquiteturas.

## Docker/Linux — executado em isolamento

- Projeto Docker exclusivo em host autorizado, com rede interna, volumes próprios,
  filesystem raiz somente leitura, usuário não root, todas as capabilities
  removidas e no-new-privileges. Não foi uma VM de kernel exclusivo.
- Limites: bridge 256 MiB/0,5 CPU/64 PIDs; API sintética 64 MiB/0,2 CPU/64 PIDs;
  Grafana 384 MiB/0,5 CPU/128 PIDs. Reserva de memória/disco verificada.
- Python 3.12.16 em Linux/amd64; Docker 29.7.2, Compose 5.4.0. Base resolvida
  por digest, registrada em VERSIONS.json e fixada no Dockerfile por índice.
- Build sem rede no estágio RUN; nenhum pip/apt adicional instalado. Os
  13 testes existentes passaram dentro do container com network=none.
- Compose original validado com parâmetros sintéticos. A instalação de teste
  usou uma projeção: API HTTPS simulada com CA própria, rede internal=true,
  Grafana e volumes descartáveis separados. Nenhum volume de produção montado.
- A porta inicialmente solicitada não ficou publicada na rede interna. O acesso
  de teste foi feito por SSH em loopback diretamente ao IP do Grafana isolado;
  não se alterou firewall, daemon Docker ou rede de produção para contornar isso.
- Grafana 13.1.6 e Infinity 4.1.8 com assinatura válida. Canvas/consultas
  compartilhadas, provisioning e proxy autenticado de imagens funcionaram.
- Os dez SVGs (oito instrumentos, desenho e detalhe) passaram por parsing XML
  e pelo proxy Grafana. GET sem token foi recusado tanto no JSON quanto no SVG.
- Quarenta GETs paralelos de /cockpit, em oito workers, passaram com JSON íntegro,
  Content-Length correto e sem EOF. Restart do bridge preservou estado/histórico.
- Limites, mounts, usuários e ausência de segredos nos logs da fixture conferidos.

## API real — executado somente GET

Foi executado um único ciclo, com **13 GETs**, deadline e orçamento de chamadas
do coletor, sem redirects ou proxy herdado e com TLS/hostname validados. A chave
existente permaneceu no host autorizado e foi fornecida ao processo isolado por
stdin, somente em memória: não foi gravada no pacote, variável de ambiente,
argumento de comando, imagem, snapshot exportado ou log. Não se criou chave,
permissão nova, login legado ou polling contínuo paralelo.

Paginação, dispositivos, associações de clientes e estatísticas foram lidos.
CPU, memória, uptime e taxas de uplink foram preenchidos para o equipamento
explicitamente selecionado. Os oito instrumentos geraram XML válido. IPs, MACs,
nomes, UUIDs, domínio, credenciais e respostas privadas não integram este relatório
nem o ZIP; o snapshot privado transitório foi descartado com o container.

Temperatura e potência PoE não foram inventadas: sem suplemento autorizado,
continuaram desconhecidas. Este teste não homologou um adaptador de UniFi OS ou
Network local nem comparou medições de tráfego em laboratório calibrado. Confirme
campos e unidades na documentação da versão que será usada por quem instalar.

## Falhas e recuperação — somente API sintética

- HTTP 503 preservou a última amostra e acrescentou lacuna ao histórico, sem zeros.
  Uma observação de cinco segundos confirmou ausência de retry imediato; não
  foi uma medição prolongada de todos os intervalos de backoff.
- HTTP 403 suspendeu o polling mesmo após a API simulada voltar. Foi necessário
  reinício explícito para retomar, preservando as lacunas anteriores.
- Certificado sintético não confiável foi recusado, sem fallback inseguro.
- Nenhuma dessas falhas foi provocada na API real; não houve GETs reais adicionais.

## Navegador e apresentação

### Revisão RC2 — cartões e títulos em telas estreitas

Nova fixture Docker/Linux exclusiva, com API HTTPS **sintética** e sem GET real
adicional. Os 15 testes (13 anteriores + 2 de layout) passaram no Windows e no
container Linux. Preservação das consultas e dos options do Canvas, oito cartões,
ausência de sobreposição na grade e descrições dos títulos verificadas por teste.

No navegador: padrão em 1440×900 com quatro cartões por linha; compacto em
900×900 com dois; compacto em 600×900 com empilhamento móvel nativo em uma coluna.
Títulos sem truncamento e instrumentos legíveis nas capturas conferidas. Sem
erros de console na conferência compacta. Viewport temporário restaurado ao final.
São dois JSONs de importação, não mudança automática de quatro para duas colunas.
As descrições longas permanecem no ícone de informação; assinatura IOP preservada.
Temperatura/PoE ausentes na fixture continuam "Sem dados". Não foi repetido o
teste manual de seleção de portas nesta revisão; options e consultas permanecem
idênticos. O teste manual descrito abaixo pertence à RC1.

O desenho UDM e o detalhe de porta conservam a geometria anterior: em telefone
podem exigir tela mais ampla para ler detalhes. Não foi homologada toda matriz
de aparelhos, zooms, versões Grafana ou acessibilidade.

### Registro de navegador RC1 (anterior ao refinamento)

Viewer anônimo foi usado **somente na fixture sintética, sem porta publicada e
acessível por túnel loopback**. Não é recomendação para produção ou dados reais.
O navegador confirmou oito instrumentos, assinatura/desenho IOP, histórico e
inventário. Clique na porta 4 abriu o popup; seu link selecionou port=4 e mostrou
100 Mb/s sintéticos. Watts e RX/TX por porta ausentes ficaram "Sem dados".
Não foram observados erros de console nessa conferência.

A largura testada deixou cartões/títulos apertados quando o menu lateral estava
aberto. O acabamento responsivo/comercial ainda merece revisão antes de divulgar;
não foi feita uma matriz completa mobile/desktop. A navegação de porta pelo Canvas
tem duas etapas (popup + link), não o comportamento customizado do mapa particular.

## Achados da fixture e limites restantes

O primeiro bind de código tinha permissões restritas para o UID não root e os
testes não puderam importar o módulo. Corrigiu-se somente a permissão do diretório
de código público da fixture. Também foi corrigida a codificação do título do
ambiente sintético ao transportar o harness pelo Windows. Os logs das tentativas
foram preservados; não foram correções no coletor público nem na produção.

Não executados: soak prolongado, outras versões/modelos de console, ARM, adaptador
suplementar real, restore funcional de produção ou análise completa de CVEs. As
referências de versões/digests não são garantia de segurança futura. A compatibilidade
com o endpoint real testado não autoriza prometer todos os campos a terceiros.

## Preservação, evidências e rollback

As evidências privadas incluem preimagens, manifests de fontes, logs, versões,
identidades dos recursos exclusivos e hashes antes/depois dos containers e
configurações de produção. Esses arquivos privados não integram a divulgação.
O candidato ZIP usa allowlist, inclui este relatório sanitizado e VERSIONS.json,
e recebe SHA256SUMS e hash externo antes de qualquer publicação.

A finalização para/remove somente containers, redes e volumes identificados da
fixture; não usa prune, down -v global, restauração de banco ou restart da produção.
Preimagens da documentação/Dockerfile/allowlist são preservadas com SHA-256 para
reversão seletiva, sem reset do checkout. Não houve commit, push ou publicação.
Produção, coleta anterior e LAB não foram alterados.

## Registro histórico de 04/12/2026 — estado anterior, superado pela etapa acima

Status: aguardando ambiente isolado autorizado. Não aprovado para publicação
como release estável. Este registro não substitui testes de instalação.

## Pré-verificação executada (somente leitura)

- Windows de trabalho: Docker ausente; WSL não instalado.
- Controlador Linux existente: Python disponível; Docker e Podman ausentes.
- Nenhum runtime instalado ou configuração de host alterada.
- Docker de produção não foi usado como laboratório. LAB não foi acessado.
- API real não consultada nesta etapa; nenhuma chave copiada, exibida ou
  montada em outro ambiente. Nenhum teste Docker declarado como executado.

Os 13 testes offline e a fixture Grafana Windows anteriores continuam
documentados em VALIDATION.md; não são homologação Docker/Linux/API real.

## Próxima etapa após definição da VM

1. Confirmar VM descartável fora da produção/LAB e acesso já autorizado.
2. Verificar recursos, Docker/Compose, TLS, rede e destinos permitidos.
3. Verificar manifesto do pacote e resolver digest da imagem de base.
4. Construir a imagem; testar usuário não root, volume, secrets, healthcheck,
   reinicialização, persistência e autenticação com fixtures sintéticas.
5. Definir como disponibilizar a chave com segurança, sem copiá-la de produção
   implicitamente. Confirmar permissões e limites de chamadas antes da API real.
6. Realizar GETs limitados, sem polling duplicado contínuo; verificar paginação,
   unidades, campos ausentes, frescor, erro/backoff e ausência de segredos nos logs.
7. Testar Grafana isolado, seleção de portas, imagens autenticadas e históricos.
8. Registrar resultados, limites, versões/digests e SHA-256 antes de publicar.

## Rollback e preservação

Nenhuma implantação foi realizada; não há rollback de serviço a executar.
Para futura homologação, identificar exatamente projeto Compose, diretório e
volumes exclusivos da fixture. Guardar preimages/configurações e manifesto antes
de qualquer alteração; ao terminar, parar somente os recursos da fixture e
preservar as evidências. Não executar limpeza global de Docker, remover imagens
compartilhadas ou restaurar bancos/volumes de produção.

Este arquivo é um registro novo. Para desfazer apenas a documentação, verificar
o manifesto da sessão e comparar alterações posteriores antes de remover este
registro. Não resetar o checkout nem alterar os demais arquivos.
