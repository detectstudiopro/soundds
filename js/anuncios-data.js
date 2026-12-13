/* Catálogo del juego «Adivina el anuncio» (4.3.0).
 *
 * Método INVERSO (Albert, 13/12/2026): en vez de guardar canciones y buscar
 * su anuncio, se parte de la campaña («el anuncio de X del año Y») y se
 * busca el vídeo de ESE anuncio. El «inicio» es el segundo donde suena el
 * jingle/el cierre de marca (en los cortos, el principio entero).
 *
 * Verificado campaña a campaña con yt-dlp el 13/12/2026 (ID, duración y
 * título reales). Si un vídeo deja de poder embeber la revelación lo avisa
 * en la propia tarjeta y el juego sigue sin él.
 */
const ANUNCIOS_DATA = [
 {
  "marca": "Cola Cao",
  "producto": "Jesulín de Ubrique",
  "ano": "1995",
  "sector": "comida",
  "video": "pT8_G3pERBM",
  "inicio": 0,
  "duracion": 31
 },
 {
  "marca": "Gallina Blanca",
  "producto": "Caldo de pollo",
  "ano": "Años 90",
  "sector": "comida",
  "video": "nKogPJe_NVw",
  "inicio": 0,
  "duracion": 33
 },
 {
  "marca": "El Almendro",
  "producto": "Vuelve a casa por Navidad",
  "ano": "2026",
  "sector": "navidad",
  "video": "77A3_LVCXlc",
  "inicio": 96,
  "duracion": 110
 },
 {
  "marca": "Campofrío",
  "producto": "Polarizados (Navidad)",
  "ano": "2011",
  "sector": "comida",
  "video": "C8zRR09qXKo",
  "inicio": 160,
  "duracion": 174
 },
 {
  "marca": "Lotería de Navidad",
  "producto": "Compartirlo es extraordinario",
  "ano": "2024",
  "sector": "navidad",
  "video": "BkbDpQ1pNts",
  "inicio": 76,
  "duracion": 90
 },
 {
  "marca": "Cruzcampo",
  "producto": "Con mucho acento (Lola Flores)",
  "ano": "2010",
  "sector": "bebida",
  "video": "7sUj9gBsA7k",
  "inicio": 47,
  "duracion": 61
 },
 {
  "marca": "Nescafé",
  "producto": "Spot clásico de TV",
  "ano": "Clásico",
  "sector": "bebida",
  "video": "W5BJgIfn_-k",
  "inicio": 52,
  "duracion": 66
 },
 {
  "marca": "Fanta",
  "producto": "Fanta 90s",
  "ano": "1994",
  "sector": "bebida",
  "video": "wDe5WkZD5PU",
  "inicio": 0,
  "duracion": 32
 },
 {
  "marca": "Coca-Cola",
  "producto": "Esa chica, la chispa",
  "ano": "Años 90",
  "sector": "bebida",
  "video": "eDR9JBwMeEE",
  "inicio": 0,
  "duracion": 30
 },
 {
  "marca": "Central Lechera Asturiana",
  "producto": "Parque del Oeste",
  "ano": "Anuncio TV",
  "sector": "comida",
  "video": "LiO1LWCBKRY",
  "inicio": 0,
  "duracion": 21
 },
 {
  "marca": "McDonald's",
  "producto": "I'm Lovin' It (Happy Meal)",
  "ano": "2003",
  "sector": "comida",
  "video": "MWWMeHHV3u8",
  "inicio": 0,
  "duracion": 15
 },
 {
  "marca": "Nike",
  "producto": "Just Do It",
  "ano": "1988",
  "sector": "deporte",
  "video": "0yO7xLAGugQ",
  "inicio": 0,
  "duracion": 31
 },
 {
  "marca": "Old Spice",
  "producto": "The Man Your Man Could Smell Like",
  "ano": "2010",
  "sector": "belleza",
  "video": "owGykVbfgUE",
  "inicio": 0,
  "duracion": 33
 },
 {
  "marca": "Pepsi",
  "producto": "Joy of Pepsi (Britney Spears)",
  "ano": "2001",
  "sector": "bebida",
  "video": "5fugLhNbwoY",
  "inicio": 76,
  "duracion": 90
 },
 {
  "marca": "Lotería de Navidad",
  "producto": "El Calvo",
  "ano": "2003",
  "sector": "navidad",
  "video": "ZgF1Ko301HA",
  "inicio": 50,
  "duracion": 64
 },
 {
  "marca": "SEAT",
  "producto": "Toledo",
  "ano": "1991",
  "sector": "auto",
  "video": "AqOMm2i0nRQ",
  "inicio": 0,
  "duracion": 39
 },
 {
  "marca": "Donuts",
  "producto": "¡Anda, la cartera!",
  "ano": "Años 70",
  "sector": "comida",
  "video": "GChYc42Sh1g",
  "inicio": 0,
  "duracion": 16
 },
 {
  "marca": "La Casera",
  "producto": "Si no hay La Casera, nos vamos",
  "ano": "Clásico",
  "sector": "bebida",
  "video": "5zF0wF6YRRs",
  "inicio": 0,
  "duracion": 31
 },
 {
  "marca": "Schweppes",
  "producto": "Every Breath You Take",
  "ano": "Años 80",
  "sector": "bebida",
  "video": "lwF7WDYNlLM",
  "inicio": 0,
  "duracion": 33
 },
 {
  "marca": "Aquarius",
  "producto": "La Era de Aquarius",
  "ano": "Años 90",
  "sector": "bebida",
  "video": "tB9ijcELmCg",
  "inicio": 0,
  "duracion": 31
 },
 {
  "marca": "San Miguel",
  "producto": "Ciudadanos de un lugar llamado Mundo",
  "ano": "2011",
  "sector": "bebida",
  "video": "q9iS-RoiwD0",
  "inicio": 93,
  "duracion": 107
 },
 {
  "marca": "Nutella",
  "producto": "It takes energy to be a kid",
  "ano": "2011",
  "sector": "comida",
  "video": "Wt2hOu_mtAE",
  "inicio": 0,
  "duracion": 31
 },
 {
  "marca": "Fairy",
  "producto": "Fairy Spray",
  "ano": "2024",
  "sector": "hogar",
  "video": "9ZKOtV9WQqA",
  "inicio": 48,
  "duracion": 62
 },
 {
  "marca": "Don Limpio",
  "producto": "30 años",
  "ano": "2012",
  "sector": "hogar",
  "video": "C01HZFAx0Fg",
  "inicio": 0,
  "duracion": 20
 },
 {
  "marca": "Kellogg's",
  "producto": "El gallo Cornelius",
  "ano": "2024",
  "sector": "comida",
  "video": "1Ml_6is6LGw",
  "inicio": 0,
  "duracion": 31
 },
 {
  "marca": "El Pozo",
  "producto": "Jamón sin sal",
  "ano": "2001",
  "sector": "comida",
  "video": "xSsF1XTzubY",
  "inicio": 0,
  "duracion": 22
 },
 {
  "marca": "Casa Tarradellas",
  "producto": "Pase lo que pase yo estoy a tu lado",
  "ano": "Anuncio TV",
  "sector": "comida",
  "video": "J87qcOQjRCE",
  "inicio": 48,
  "duracion": 62
 },
 {
  "marca": "Vodafone",
  "producto": "Enciende la Navidad",
  "ano": "2022",
  "sector": "telecom",
  "video": "p_a7ZuTT4Ok",
  "inicio": 54,
  "duracion": 68
 },
 {
  "marca": "L'Oréal",
  "producto": "Porque tú lo vales",
  "ano": "2024",
  "sector": "belleza",
  "video": "MTrYnZtsHfo",
  "inicio": 0,
  "duracion": 15
 },
 {
  "marca": "Nivea",
  "producto": "Body Milk",
  "ano": "2024",
  "sector": "belleza",
  "video": "9BQpXaxMx3U",
  "inicio": 0,
  "duracion": 20
 },
 {
  "marca": "Axe",
  "producto": "El Efecto Axe",
  "ano": "2009",
  "sector": "belleza",
  "video": "BB3Jop9d8lw",
  "inicio": 27,
  "duracion": 41
 },
 {
  "marca": "Renault",
  "producto": "Mégane GT",
  "ano": "2011",
  "sector": "auto",
  "video": "Nr1hbhr1Ik4",
  "inicio": 33,
  "duracion": 47
 },
 {
  "marca": "Citroën",
  "producto": "Les desea genial año",
  "ano": "1988",
  "sector": "auto",
  "video": "PqVsYks6YQw",
  "inicio": 79,
  "duracion": 93
 },
 {
  "marca": "Burger King",
  "producto": "Roscón del King",
  "ano": "2023",
  "sector": "comida",
  "video": "gdT-2FdnkKM",
  "inicio": 0,
  "duracion": 20
 },
 {
  "marca": "Cadbury",
  "producto": "Gorilla (Drums)",
  "ano": "2007",
  "sector": "comida",
  "video": "Rs2z7OA3XKI",
  "inicio": 62,
  "duracion": 104
 },
 {
  "marca": "Volkswagen",
  "producto": "Singin' in the Rain (GTI)",
  "ano": "2005",
  "sector": "auto",
  "video": "_hj86TnXpgE",
  "inicio": 48,
  "duracion": 62
 },
 {
  "marca": "Coca-Cola",
  "producto": "Holidays Are Coming",
  "ano": "1995",
  "sector": "bebida",
  "video": "X13N-Bx17Oc",
  "inicio": 49,
  "duracion": 63
 },
 {
  "marca": "Duracell",
  "producto": "Bunny",
  "ano": "1979",
  "sector": "hogar",
  "video": "43VhRKJX_sk",
  "inicio": 0,
  "duracion": 34
 },
 {
  "marca": "Danone",
  "producto": "Los comienzos en TV",
  "ano": "Años 80",
  "sector": "comida",
  "video": "njZNtHoM6ZQ",
  "inicio": 0,
  "duracion": 15
 },
 {
  "marca": "Kit Kat",
  "producto": "Tómate un respiro",
  "ano": "1991",
  "sector": "comida",
  "video": "UCWyMq1EaWE",
  "inicio": 0,
  "duracion": 23
 },
 {
  "marca": "Ariel",
  "producto": "Ariel Ultra",
  "ano": "1992",
  "sector": "hogar",
  "video": "SDzRh_3uT_w",
  "inicio": 47,
  "duracion": 61
 },
 {
  "marca": "Estrella Damm",
  "producto": "Otra forma de vivir (BSO)",
  "ano": "2019",
  "sector": "bebida",
  "video": "gINHW2YopcA",
  "inicio": 189,
  "duracion": 203
 },
 {
  "marca": "Mapfre",
  "producto": "Patrocinador de la Selección Española",
  "ano": "2024",
  "sector": "hogar",
  "video": "07j5U2iFPEU",
  "inicio": 0,
  "duracion": 30
 },
 {
  "marca": "Orange",
  "producto": "Orange TV",
  "ano": "2025",
  "sector": "telecom",
  "video": "tV_jwwp4p-M",
  "inicio": 0,
  "duracion": 20
 },
 {
  "marca": "Freixenet",
  "producto": "Anuncio Freixenet Navidad 2016",
  "ano": "2016",
  "sector": "bebida",
  "video": "ClTi2u84OIY",
  "inicio": 53,
  "duracion": 67
 }
];

if (typeof window !== 'undefined') window.ANUNCIOS_DATA = ANUNCIOS_DATA;
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { ANUNCIOS_DATA };
}
