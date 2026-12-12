# ComfyUI_MinimaxH3_Style_Selector

[English](README.md)

Seletor visual de prompts de estilo para o MiniMax H3 Image. O catálogo reúne 600 estilos, com os 397 nomes e IDs do Krea2 Style Selector e 203 presets adicionais de fotografia, animação, artes tradicionais e design gráfico.
<img width="1230" height="951" alt="image" src="https://github.com/user-attachments/assets/2ca55219-4770-4f3e-a25f-bdc2b7d26fa4" />

## Como usar

1. Coloque esta pasta em `ComfyUI/custom_nodes` e reinicie o ComfyUI.
2. Adicione **ComfyUI_MinimaxH3_Style_Selector** em **MiniMax → Style**.
3. Use o menu de estilos, os botões de navegação ou a galeria. Na galeria, você pode pesquisar, ordenar, marcar favoritos e copiar o prompt.
4. No **Concatenate Text**, coloque a descrição da cena em `string_a` e conecte `style_prompt` a `string_b`. Termine a cena com um ponto e use um único espaço como delimitador. Conecte o resultado à entrada `prompt` do **MiniMax H3 Image Conditioning**. A saída `style_name` fornece o nome do preset.

Depois de atualizar o catálogo, reinicie o ComfyUI e recarregue a aba do navegador. Para comparar estilos, mantenha a cena e a seed fixas e deixe as indicações de estilo fora da descrição da cena. Cada preset já descreve a técnica, a referência e as características visuais.

Os prompts são escritos em inglês e descrevem o estilo. Para comparar as prévias, todas usam a mesma descrição de uma jovem adulta em seu quarto. As imagens da galeria são geradas com o ImageGen e armazenadas localmente em WebP com 1254 × 1254 pixels. Nos casos em que o gerador recusou uma referência direta, a prévia demonstra as técnicas visuais do estilo em uma imagem original.

## Gerar prévias com o MiniMax H3 Image local

Com o workflow `ComfyUI_MinimaxH3_Style_Selector` salvo no ComfyUI da porta 8188, execute o script com o Python da instalação.

```sh
python scripts/generate_previews.py
```

Use `--style ghibli-style` para gerar um único estilo ou `--workflow CAMINHO` para apontar para o workflow salvo em outro perfil. O script espera a fila ficar livre, envia uma imagem por vez e retoma a partir dos arquivos já validados. A galeria e o node funcionam com um catálogo e prévias locais.

## Créditos

- Os controles do node e a galeria foram adaptados do [Krea2 Style Selector](https://github.com/futurediffusion/Krea2-styles-Comfy-ui-Node), com arquitetura original do [XAV-Games](https://github.com/XAV-Games/comfyui-xav-anima-style-selector). Consulte a [licença MIT](LICENSE).
- Os nomes dos estilos herdados vêm do catálogo [Clio Style Preview](https://github.com/lumenastrum/clio-style-preview), creditado pelo projeto Krea2 ao conjunto da comunidade compilado por `u/Dear-Spend-2865`.
- Os prompts foram escritos para o MiniMax H3 Image com base em referências de cada estilo. A composição segue o [guia de prompts do MiniMax](https://github.com/MiniMax-AI/MiniMax-H3-Image/tree/main/skills/h3-image-prompt-writing). Consulte também as [referências do catálogo](docs/referencias.tsv).
