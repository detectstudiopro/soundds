# Pagaments SoundDS — botó «Pagar» preparat (27/12/2026, v5.0.5, link omplert pel coordinador 27/12/2026, NO pujat encara)

Decisió d'Albert (27/12/2026): pagaments amb targeta/PayPal a totes les
apps DS; a l'app només hi diu «Pagar» (ca/es), la tria es fa a la pàgina
de pagament. SoundDS és prova gratuïta limitada, mai «gratis 100%».

## Punt de compra trobat
- Compte Pro **15 €/any, 365 dies**: `servidor.py` `PRO_PRECIO_EUROS = 15`,
  `PRO_DIAS = 365`; botó «Fer-me Pro (15 €/any)» al perfil
  (`index.html` `#perfil-pro`) → `POST /api/pro/solicitar`; un
  administrador aprova quan té el pagament (`/api/admin/pro/resolver`).
- Prova gratuïta: 7 dies comptes nous / 30 dies Free.

## Què s'ha preparat (5.0.5, còpia de treball, sense pujar)
- `servidor.py`: `PAYMENT_LINK_PRO = ""` — **PAYMENT_LINK pendent
  d'omplir pel coordinador** (producte «SoundDS Pro», 15 €/any, compte
  DETECTSTUDIO). `/api/pro/estado` retorna `payment_link`, `referencia`
  (email o usuari) i `email`.
- `index.html` + `js/app.js`: enllaç `#perfil-pagar` «Pagar» (ample
  complet, mòbil) sota «Fer-me Pro». **Només es mostra si el link és
  `https://`**; porta `client_reference_id=<referencia>` i
  `prefilled_email=<email>`. Mentre el placeholder sigui buit, no es veu
  res nou i el flux de sol·licitud manual queda intacte.
- `js/i18n.js`: clau `pro.pagarBoton` = «Pagar» ca+es (paritat 2/2).

## Activació en rebre confirmació (webhook, peça en paral·lel — NO feta)
En `checkout.session.completed` amb `client_reference_id` = email/usuari,
fer exactament el que fa avui l'aprovació manual
(`/api/admin/pro/resolver`): `modalidad="pro"`, `pro=True`,
`pro_desde=ara`, `pro_hasta=+365 dies` (si ja era Pro, allargar des de
`pro_hasta`), marcar la sol·licitud pendent com a `aprobada`.
Idempotència per id de sessió de pagament (no activar dos cops).
Fins que el webhook existeixi, l'activació continua sent manual.

## Problemes / pendents
- **Incoherència de còpia (decisió d'Albert)**: `presentacion.html` /
  `presentacion.ca.html` i el correu de benvinguda diuen «0 € · sense
  pagar res» mentre existeix el Pro de 15 €/any. No s'ha tocat: cal
  decidir el text (prova gratuïta limitada + Pro opcional).
- Falta: crear producte/link, omplir `PAYMENT_LINK_PRO`, webhook,
  pàgina d'èxit de retorn, política de reembossament (manual de moment),
  veredicte real d'Albert a l'iPhone abans de donar-ho per bo.

## Actualització coordinador (27/12/2026)
- Producte i Payment Link creats a Stripe (live, 15 €, targeta/PayPal): https://buy.stripe.com/dRm00ka8W5s8eqN3hda3u0a
- Placeholder omplert al codi. Activació Pro: manual des d'administració en rebre l'avís de pagament fins que el webhook estigui desplegat.
