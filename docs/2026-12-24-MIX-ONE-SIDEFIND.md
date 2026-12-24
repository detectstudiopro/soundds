# Mix One + Sidefind — SoundDS 4.7.9 (local, sense pujar)

24/12/2026. Albert: «aplicar-ho tot». Idees de Mix One i Sidefind, codi propi.

## Què ja hi era
Automix/crossfade, llistes intel·ligents per criteris, escoltar junts,
paraula a paraula bàsica i ràdio de casa ja existien. S'han tancat els
forats reals, no duplicat.

## Fet
1. **Etapes per hora** a la ràdio de casa: hora, nom i filtre
   (gènere/artista/paraula). L'etapa vigent posa una cançó que encaixa com
   a següent; la que sona mai es mou ni es talla. De matinada manda
   l'última etapa.
2. **Enllaç secret d'equip**: `radio-equipo.html?k=…`, copiable i
   canviable (el vell deixa de servir). Segueix cua i etapes; l'àudio
   local sona amb el mateix enllaç. Honest: una cançó d'internet no sona
   a l'equip sense obrir SoundDS (no es fa servir la Pi per això).
3. **Crossfade configurable** 0/3/6/10 s a Configuració. Abans el pont
   començava en `ended` i podia sonar duplicat sobre la següent; ara el
   creuament comença abans del final i la vigia no hi competeix.
4. **Regles combinables**: gènere, artista, anys, vegades escoltada,
   sense escoltar fa dies, només favorites i ordre. Es desen com a regla
   i s'actualitzen soles com les altres intel·ligents.
5. **Paraula a paraula** a l'app principal: temps repartits fins a la
   frase següent (abans 4 s fixos), paraula que s'omple mentre es canta,
   i lletra plana sincronitzada que també es repinta per paraules.
6. **Junts**: l'amfitrió manda la fitxa completa; l'invitat segueix
   encara que no tingui la cançó a la seva biblioteca.

## Verificat
`tests/rapid.sh` sencer en verd, inclosos MediaSession, vistes, espera
sense cobertura i els tests nous `test_mix_sidefind.py/.js`.
Captures mòbil 390×844 a `~/workspace/proactivity/soundds-mix-sidefind/`.

## No fet / pendent
- Pujar a producció: pendent del sí d'Albert.
- Prova real a l'iPhone: crossfade bloquejat/CarPlay i junts amb dues
  persones.
- Equip de so amb cançons d'internet: només segueix cua/etapes; àudio
  només de fitxers locals, per no carregar la Pi.
