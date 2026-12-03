# Observatório dos Trinta-réis de São Paulo

Plataforma de consulta e visualização de registros de ocorrência de trinta-réis no estado de São Paulo. A fonte de dados é o [GBIF](https://www.gbif.org/), com atualização automatizada por GitHub Actions e publicação pelo GitHub Pages.

> **Estado do projeto:** consulta GBIF validada e dados publicados no dashboard. A rotina automática está programada para executar semanalmente, às segundas-feiras, às 08h17 UTC (05h17 no horário de Brasília).

## Dashboard publicado

https://marciomottabio.github.io/observatorio-trintareis-sp/dashboard/

## Escopo

Táxons de interesse:
- *Thalasseus maximus*
- *Thalasseus acuflavidus* (incluindo registros históricos associados a *eurygnathus*, preservando a identificação original do GBIF)
- *Sterna hirundinacea*

Recorte geográfico: registros do estado de São Paulo, Brasil.

## Atualização e publicação dos dados

O workflow `.github/workflows/atualizar-gbif.yml`:
1. solicita um novo download autenticado à API do GBIF em formato Darwin Core Archive (DwC-A);
2. aguarda a conclusão e extrai occurrence.txt, preservando os campos Darwin Core e os campos administrativos enriquecidos pelo GBIF;
3. valida os campos essenciais, unicidade de `gbifID`, país, estado, status e os três táxons esperados;
4. aplica limites mínimos de registros baseados na extração de referência (3.249 registros; 2.445 *T. maximus*, 683 *S. hirundinacea* e 121 *T. acuflavidus*);
5. prepara `data/processed/occurrences.json` e `metadata.json`;
6. publica os arquivos processados no repositório somente se todas as verificações forem aprovadas.

O workflow `.github/workflows/pages.yml` publica o dashboard após uma atualização GBIF bem-sucedida. A extração bruta e os relatórios são mantidos como artefato de execução por 30 dias.

Para executar manualmente, acesse **Actions → Atualizar e publicar dados GBIF → Run workflow**.

## Qualidade dos registros e cautelas

- Um registro GBIF é uma ocorrência documentada, não uma unidade independente de abundância populacional.
- `individualCount` é apresentado como número de indivíduos reportados nas ocorrências com contagem informada; não deve ser interpretado como estimativa populacional.
- Os registros são preservados, inclusive quando há mais de um registro na mesma data e coordenadas. Não é realizada deduplicação automática com base apenas em data e posição.
- Coordenadas com problemas assinalados pelo GBIF (`GEODETIC_DATUM_INVALID` ou `SUSPECTED_NEGATED_LONGITUDE`) permanecem na base, mas não são plotadas no mapa até revisão. Registros sem coordenadas ou com valores inválidos também não são plotados.
- A contagem de registros e os gráficos incluem todos os registros aprovados, inclusive aqueles cujas coordenadas foram retiradas temporariamente do mapa.
- A identificação municipal é processada a partir de `municipality` e `county`; na ausência desses campos, `level2Name` só é aceito como georreferência administrativa do GBIF quando `level2Gid` identifica o estado de São Paulo e `coordinateQuality` é `accepted`.
- Os nomes municipais são confrontados com a API de Localidades do IBGE para a UF 35. Se a API estiver indisponível, o processamento utiliza uma lista de contingência restrita aos municípios identificados na extração atual.
- Divergências entre `municipality`, `county` e `level2Name`, nomes não reconhecidos pelo IBGE e georreferências não validadas não recebem atribuição municipal. Os campos originais são preservados no JSON.
- A tabela municipal do dashboard distingue a origem da identificação (`municipality`, `county` ou `level2Name (GBIF)`). A contagem é de registros, não de indivíduos.
- A validação automática impede publicar extrações vazias, com identificadores GBIF ausentes/duplicados, país/estado divergentes, status inesperado, táxons fora do escopo ou contagens abaixo dos limites históricos.
- A primeira atualização foi comparada integralmente por `gbifID` com o arquivo de referência: os 3.249 registros de referência estavam presentes e foram identificados 98 registros adicionais de *T. acuflavidus*.

## Fontes e citação

- Global Biodiversity Information Facility (GBIF). Cada download possui DOI próprio, registrado em `data/processed/metadata.json`.
- Instituto Chico Mendes de Conservação da Biodiversidade (ICMBio). **Dados de ocorrência de espécies do Sistema de Autorização e Informações de Biodiversidade (SISBio)**. Dataset GBIF: `ffe38a37-d659-4b1a-a935-5a5264e3cc0a`. DOI: [10.71819/wrldzz](https://doi.org/10.71819/wrldzz). Licença CC BY 4.0. [Metadados e versões do conjunto](https://ipt.icmbio.gov.br/resource?r=sisbio_ocorrencia).

## Organização

- `dashboard/`: interface web estática (HTML, CSS e JavaScript).
- `scripts/`: consulta, validação e processamento dos dados GBIF.
- `data/reference/`: documentação da extração inicial de referência.
- `data/processed/`: arquivos JSON consumidos pelo dashboard.
- `.github/workflows/`: automação de atualização GBIF e publicação pelo GitHub Pages.

## Credenciais

Os Secrets `GBIF_USER`, `GBIF_PASSWORD` e `GBIF_EMAIL` são armazenados nas configurações do repositório GitHub Actions. Não devem ser inseridos no código, nos arquivos de dados ou nos logs.

## Licença

A licença do código e a atribuição dos dados devem respeitar, respectivamente, a licença definida pelo projeto e as condições de uso dos datasets de origem no GBIF. Consulte os metadados de cada conjunto para os termos aplicáveis.
