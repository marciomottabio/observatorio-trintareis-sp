# Observatório dos Trinta-réis de São Paulo

Plataforma de consulta e visualização de registros de ocorrência de trinta-réis no estado de São Paulo. A fonte de dados planejada é o [GBIF](https://www.gbif.org/), com atualização automatizada por GitHub Actions e publicação pelo GitHub Pages.

> **Estado do projeto:** estrutura inicial. A consulta automatizada ainda precisa ser validada contra o arquivo CSV de referência antes de substituir ou publicar qualquer conjunto de dados.

## Escopo inicial

Táxons de interesse:
- *Thalasseus maximus*
- *Thalasseus acuflavidus* (incluindo os registros históricos associados a *eurygnathus*, preservando a identificação original)
- *Sterna hirundinacea*

Recorte geográfico: registros do estado de São Paulo, Brasil.

## Organização

- `dashboard/`: interface web estática (HTML, CSS e JavaScript).
- `scripts/`: consulta, validação e processamento dos dados GBIF.
- `data/reference/`: documentação da extração inicial de referência. O CSV original deve ser adicionado pelo mantenedor quando necessário.
- `data/processed/`: saídas JSON usadas pelo dashboard.
- `.github/workflows/`: automação de atualização e publicação.

## Como executar localmente

Requer Python 3.11 ou superior.

```bash
python -m pip install -r requirements.txt
python scripts/validate_reference.py --csv caminho/para/arquivo.csv
```

A atualização GBIF será habilitada após configurar os Secrets `GBIF_USER`, `GBIF_PASSWORD` e `GBIF_EMAIL` no repositório. A primeira execução será manual para validar a consulta e comparar sua composição com o CSV de referência.

## Metodologia e cautelas

1. Um registro GBIF é uma ocorrência documentada, não uma unidade independente de abundância populacional.
2. `individualCount` é apresentado como número de indivíduos reportados nas ocorrências com contagem informada; não deve ser interpretado como estimativa populacional.
3. Registros históricos e identificações taxonômicas originais são preservados para rastreabilidade.
4. Registros sem coordenadas não serão descartados automaticamente das tabelas, mas não aparecerão no mapa.
5. Dados novos não substituirão os dados publicados se a validação da extração falhar.
6. Cada atualização deverá registrar data, identificador GBIF do download, quantidade de registros e parâmetros de consulta.

## Fontes e citação

Os dados de ocorrência são disponibilizados pelo [Global Biodiversity Information Facility (GBIF)](https://www.gbif.org/). Cada download GBIF possui DOI próprio; o DOI e a data da extração efetivamente utilizados serão registrados nos metadados gerados pela rotina.

## Licença

A licença do código e a atribuição dos dados devem respeitar, respectivamente, a licença definida pelo projeto e as condições de uso dos datasets de origem no GBIF. A atribuição detalhada será exibida junto aos dados após a primeira extração validada.
