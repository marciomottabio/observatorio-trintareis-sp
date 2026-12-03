# Incorporação no WordPress

Após ativar o GitHub Pages, o endereço esperado da aplicação será:

`https://marciomottabio.github.io/observatorio-trintareis-sp/dashboard/`

O endereço só estará ativo depois de configurar Pages com a origem **GitHub Actions** e concluir uma publicação bem-sucedida.

Exemplo de incorporação:

```html
<iframe
  src="https://marciomottabio.github.io/observatorio-trintareis-sp/dashboard/"
  title="Observatório dos Trinta-réis de São Paulo"
  loading="lazy"
  style="width:100%;height:1100px;border:0;"
  allow="fullscreen">
</iframe>
```

Verifique se o editor/plano WordPress permite iframes e se a política de segurança do site permite incorporar conteúdo de `github.io`. O dashboard é hospedado separadamente; não implantar estes arquivos diretamente sobre o tema ou plugins do WordPress.
