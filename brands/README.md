# Immagini per `home-assistant/brands`

Home Assistant **non** carica il logo di un'integrazione dal repository dell'integrazione
stessa. Il frontend lo chiede sempre alla CDN ufficiale:

```
https://brands.home-assistant.io/_/foxess_charger/icon.png
```

Il prefisso `_/` è lo spazio dedicato alle **integrazioni personalizzate**. Finché quel
percorso restituisce 404, Home Assistant mostra l'icona generica: non esiste alcun modo
supportato per sovrascriverla in locale.

Il contenuto di questa cartella è il set di file pronto per aprire una pull request sul
repository [`home-assistant/brands`](https://github.com/home-assistant/brands).

## File presenti

| File | Dimensioni | Regola del repository brands |
|---|---|---|
| `icon.png` | 256 × 256 | quadrata, esattamente 256 px |
| `icon@2x.png` | 512 × 512 | quadrata, esattamente 512 px |
| `logo.png` | 750 × 256 | lato corto tra 128 e 256 px |
| `logo@2x.png` | 1500 × 512 | lato corto tra 256 e 512 px |

Tutti PNG con canale alpha e angoli trasparenti, senza margini vuoti attorno al soggetto e
senza elementi grafici di Home Assistant (vietati per le integrazioni di terze parti).

## Come aprire la pull request

```bash
gh repo fork home-assistant/brands --clone --remote
cd brands
git checkout -b add-foxess-charger
mkdir -p custom_integrations/foxess_charger
cp /percorso/di/questo/repo/brands/custom_integrations/foxess_charger/*.png custom_integrations/foxess_charger/
git add custom_integrations/foxess_charger
git commit -m "Add images for foxess_charger custom integration"
git push -u origin add-foxess-charger
gh pr create --title "Add images for foxess_charger custom integration" --body "Custom integration: https://github.com/CarloFalco/foxess_charger"
```

In alternativa via interfaccia web: fai *fork* del repository, carica i quattro file in
`custom_integrations/foxess_charger/` e apri la PR.

La CI del repository verifica automaticamente dimensioni e formato. Dopo il merge la CDN
si aggiorna nel giro di poco; per vedere il cambiamento in Home Assistant può servire uno
svuotamento della cache del browser (`Ctrl+F5`).

## Varianti per il tema scuro (opzionali)

Il repository accetta anche `dark_icon.png`, `dark_icon@2x.png`, `dark_logo.png` e
`dark_logo@2x.png`, usati quando l'interfaccia è in tema scuro. Le immagini attuali hanno
un fondo blu notte con soggetto bianco/arancio, quindi restano leggibili su entrambi i
temi: le varianti dark non sono necessarie.

## Rigenerare le immagini

Le immagini sono generate proceduralmente con Pillow; lo script sorgente non fa parte di
questo repository. Se vuoi modificarle, sostituisci semplicemente i PNG rispettando le
dimensioni della tabella qui sopra.
