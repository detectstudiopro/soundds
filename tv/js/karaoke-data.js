/* Canciones para el KARAOKE de la tele (4.3.22).
 *
 * De dónde sale cada cosa:
 *   - Las que traen «video» usan los MISMOS identificadores que el catálogo
 *     de FAMOSAS_CANCIONES, ya verificados con yt-dlp el 13/12/2026: así
 *     suenan seguro sin volver a comprobar uno por uno.
 *   - Las catalanas NO traen video a propósito: no se habían verificado.
 *     Se buscan en el servidor la primera vez que se abre el grupo
 *     («<título> <artista> karaoke») y el identificador se guarda en el
 *     navegador, así la segunda vez ya suena al instante.
 *
 * Que una canción esté aquí NO garantiza el karaoke: la letra sincronizada
 * se comprueba en lrclib y la pantalla marca con ✓ solo las que la tienen.
 * Si un día sobra o falta alguna, se añade o se quita de esta lista.
 *
 * idioma: 'ca' (catalanas), 'es' (españolas y latinas), 'en' (extranjeras)
 */
const KARAOKE_CANCIONES = [
 /* --- Catalanas --- */
 { titulo: "L'estaca", artista: 'Lluís Llac', idioma: 'ca' },
 { titulo: 'Al vent', artista: 'Raimon', idioma: 'ca' },
 { titulo: 'Campanades a morts', artista: 'Raimon', idioma: 'ca' },
 { titulo: 'Viatge a Ítaca', artista: 'Lluís Llac', idioma: 'ca' },
 { titulo: 'Boig per tu', artista: 'Sau', idioma: 'ca' },
 { titulo: 'Camins', artista: 'Sopa de Cabra', idioma: 'ca' },
 { titulo: 'El pont de les set bores', artista: 'Sopa de Cabra', idioma: 'ca' },
 { titulo: 'Anem a la platja', artista: 'Boom Boom Catholics', idioma: 'ca' },
 { titulo: 'Dins aquest món feliç', artista: 'Els Pets', idioma: 'ca' },
 { titulo: 'Bon dia', artista: 'Tomeu Penya', idioma: 'ca' },

 /* --- Españolas y latinas (IDs ya verificados) --- */
 { titulo: 'La Bamba', artista: 'Ritchie Valens', idioma: 'es', video: 'HwjkTH5xCTw' },
 { titulo: 'Volver', artista: 'Carlos Gardel', idioma: 'es', video: 'jvHIVqg-g3s' },
 { titulo: 'La chica de ayer', artista: 'Nacha Pop', idioma: 'es', video: '2pRmTJjBr6c' },
 { titulo: 'A quién le importa', artista: 'Alaska y Dinarama', idioma: 'es', video: '2uQhdDtdXg0' },
 { titulo: 'Hijo de la luna', artista: 'Mecano', idioma: 'es', video: 'OwGG5fX7bxY' },
 { titulo: 'Me colé en una fiesta', artista: 'Mecano', idioma: 'es', video: 'FvVoBFxtHC8' },
 { titulo: 'La puerta de Alcalá', artista: 'Ana Belén y Víctor Manuel', idioma: 'es', video: 'jKbGg0BqOZg' },
 { titulo: 'La flaca', artista: 'Jarabe de Palo', idioma: 'es', video: 'r2g0pM3PMNQ' },
 { titulo: 'Sobreviviré', artista: 'Mónica Naranjo', idioma: 'es', video: 'xErS7G3-tCQ' },
 { titulo: 'Corazón partío', artista: 'Alejandro Sanz', idioma: 'es', video: 'ZMUqIoDtSwc' },
 { titulo: 'Y nos dieron las diez', artista: 'Joaquín Sabina', idioma: 'es', video: 'J3OtzDWBwOo' },
 { titulo: 'Macarena', artista: 'Los del Río', idioma: 'es', video: 'zWaymcVmJ-A' },
 { titulo: 'Aserejé', artista: 'Las Ketchup', idioma: 'es', video: 'arZZw8NyPq8' },
 { titulo: 'La tortura', artista: 'Shakira', idioma: 'es', video: 'Dsp_8Lm1eSk' },
 { titulo: 'Ave María', artista: 'David Bisbal', idioma: 'es', video: 'gra-sIV1n4U' },
 { titulo: 'El baile del gorila', artista: 'Melody', idioma: 'es', video: 'LJ5cGdv9exk' },
 { titulo: 'Camisa negra', artista: 'Juanes', idioma: 'es', video: 'kRt2sRyup6A' },
 { titulo: 'Gasolina', artista: 'Daddy Yankee', idioma: 'es', video: 'CCF1_jI8Prk' },
 { titulo: 'Bailando', artista: 'Enrique Iglesias', idioma: 'es', video: 'NUsoVlDFqZg' },
 { titulo: 'Despacito', artista: 'Luis Fonsi ft. Daddy Yankee', idioma: 'es', video: 'kJQP7kiw5Fk' },
 { titulo: 'Tusa', artista: 'Karol G ft. Nicki Minaj', idioma: 'es', video: 'tbneQDc2H3I' },

 /* --- Extranjeras (IDs ya verificados) --- */
 { titulo: 'Billie Jean', artista: 'Michael Jackson', idioma: 'en', video: 'Zi_XLOBDo_Y' },
 { titulo: 'Like a Prayer', artista: 'Madonna', idioma: 'en', video: '79fzeNUqQbQ' },
 { titulo: 'Take On Me', artista: 'a-ha', idioma: 'en', video: 'djV11Xbc914' },
 { titulo: "Sweet Child O' Mine", artista: "Guns N' Roses", idioma: 'en', video: '1w7OgIMMRc4' },
 { titulo: "Livin' on a Prayer", artista: 'Bon Jovi', idioma: 'en', video: 'lDK9QqIzhwk' },
 { titulo: 'Careless Whisper', artista: 'George Michael', idioma: 'en', video: 'izGwDsrQ1eQ' },
 { titulo: '...Baby One More Time', artista: 'Britney Spears', idioma: 'en', video: 'C-u5WLJ9Yk4' },
 { titulo: 'Wannabe', artista: 'Spice Girls', idioma: 'en', video: 'gJLIiF15wjQ' },
 { titulo: 'Smells Like Teen Spirit', artista: 'Nirvana', idioma: 'en', video: 'hTWKbfoikeg' },
 { titulo: 'All Star', artista: 'Smash Mouth', idioma: 'en', video: 'L_jWHffIx5E' },
 { titulo: 'Crazy in Love', artista: 'Beyoncé', idioma: 'en', video: 'ViwtNLUqkMY' },
 { titulo: 'Viva la Vida', artista: 'Coldplay', idioma: 'en', video: 'dvgZkm1xWPE' },
 { titulo: 'Poker Face', artista: 'Lady Gaga', idioma: 'en', video: 'bESGLojNYSo' },
 { titulo: 'Single Ladies', artista: 'Beyoncé', idioma: 'en', video: '4m1EFMoRFvY' },
];

/* Se publica igual que FAMOSAS_CANCIONES y ANUNCIOS_DATA: la tele lo lee
   por `window.` y las pruebas por `require()`. */
if (typeof window !== 'undefined') window.KARAOKE_CANCIONES = KARAOKE_CANCIONES;
if (typeof module !== 'undefined' && module.exports) {
  module.exports = { KARAOKE_CANCIONES };
}