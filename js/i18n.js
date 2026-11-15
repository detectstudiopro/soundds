/* SoundDS — internacionalización.
 * Dos idiomas propios, con el desplegable en la cabecera. La elección se
 * guarda por usuario en el servidor (y en localStorage como respaldo), no en
 * un fichero compartido con SkateDS. */

export const TEXTOS = {
  es: {
    'nav.inicio': 'Inicio', 'nav.buscar': 'Buscar', 'nav.biblio': 'Biblioteca', 'nav.fav': 'Favoritos',
    'buscar.pista': 'Escribe al menos dos letras para buscar.',
    'buscar.buscando': 'Buscando en casa y en las fuentes…',
    'buscar.deCasa': 'En tu biblioteca',
    'buscar.fragmento': 'fragmento de 30 s',
    'buscar.guardar': 'Guardar',
    'buscar.sinFuente': 'No hay ninguna fuente que pueda reproducir esta canción.',
    'ayuda.guardarFicha': 'Guardar en la biblioteca: solo la ficha con sus datos, no el audio',
    'acceso.titulo': 'SoundDS', 'acceso.usuario': 'Usuario', 'acceso.clave': 'Contraseña',
    'acceso.entrar': 'Entrar', 'acceso.crear': 'Crear cuenta familiar', 'acceso.olvido': 'Olvidé mi contraseña',
    'registro.titulo': 'Crear cuenta', 'registro.correo': 'Correo (para recuperar la clave)',
    'registro.crear': 'Crear cuenta', 'comun.volver': 'Volver', 'comun.cerrar': 'Cerrar',
    'recordar.titulo': 'Recuperar acceso', 'recordar.enviar': 'Enviar código',
    'recordar.codigo': 'Código recibido', 'recordar.nueva': 'Contraseña nueva',
    'recordar.enviado': 'Si el correo existe, te hemos enviado un código.',
    'recordar.cambiar': 'Cambiar contraseña',
    'inicio.sub': 'Seguid escuchando', 'buscar.ph': 'Canciones, artistas, álbumes…',
    'inicio.toda': 'Ver toda la biblioteca',
    'inicio.reanudar': 'Seguir desde',
    'inicio.sinHistorial': 'Todavía no has escuchado nada aquí. Toca una canción para empezar.',
    'bib.iconos': 'Iconos', 'bib.lista': 'Lista', 'fav.sub': 'Tus canciones guardadas',
    'config.titulo': 'Configuración',
    'perfil.cambiarClave': 'Cambiar contraseña', 'perfil.idioma': 'Idioma: Español',
    'perfil.claveActual': 'Contraseña actual', 'perfil.claveNueva': 'Contraseña nueva',
    'admin.titulo': 'Admin', 'admin.usuarios': 'Usuarios', 'admin.correo': 'Correo',
    'admin.visual': 'Visual', 'admin.sistema': 'Sistema', 'admin.version': 'Versión',
    'admin.thUsuario': 'Usuario', 'admin.thCorreo': 'Correo', 'admin.thRol': 'Rol',
    'admin.thEstado': 'Estado', 'admin.anadir': 'Añadir',
    'admin.nuUsuario': 'Usuario', 'admin.nuCorreo': 'Correo', 'admin.guardar': 'Guardar',
    'admin.correoAyuda': 'Servidor SMTP para enviar los códigos de recuperación.',
    'admin.smtpHost': 'Servidor', 'admin.smtpPuerto': 'Puerto',
    'admin.smtpUsuario': 'Usuario', 'admin.smtpClave': 'Contraseña',
    'admin.idiomaDef': 'Idioma por defecto', 'admin.vistaDef': 'Vista de biblioteca',
    'admin.sistemaAyuda': 'SoundDS mantiene sus datos separados de SkateDS.',
    'admin.letrasInternet': 'Buscar letras en internet',
    'ayuda.letrasInternet': 'Si una canción no tiene letra, se busca una vez por su título, artista y duración en lrclib.net (servicio libre y gratuito) y se guarda en el equipo. No viaja el nombre de ningún usuario ni su correo. Desactívalo si prefieres que nada salga de casa.',
    'admin.resembrar': 'Recargar biblioteca de ejemplo',
    'admin.probarCorreo': 'Enviar correo de prueba',
    'est.vacio': 'No hay nada que mostrar todavía.',
    'est.yaEnBiblioteca': 'Ya estaba en la biblioteca: es la misma ficha.',
    'est.sinResultados': 'Sin resultados.',
    'est.claveCambiada': 'Contraseña cambiada.', 'est.favorito': 'Añadido a favoritos.',
    'est.noFavorito': 'Quitado de favoritos.', 'est.guardado': 'Guardado.',
    'err.usuarioClave': 'Usuario o contraseña incorrectos.',
    'err.sesion': 'Tu sesión ha caducado. Entra de nuevo.',
    'err.red': 'No se ha podido conectar con el servidor.',

    /* --- ayuda: qué hace cada cosa --- */
    'ayuda.abrir': 'Ayuda: explica qué hace cada botón',
    'ayuda.perfil': 'Configuración: cambiar contraseña e idioma',
    'ayuda.config': 'Admin: usuarios, correo y aspecto (solo administrador)',
    'ayuda.salir': 'Salir de tu cuenta',
    'ayuda.idioma': 'Cambiar el idioma de la interfaz',
    'ayuda.cerrar': 'Cerrar esta ventana',
    'ayuda.titulo': 'Ayuda',
    'ayuda.intro': 'Qué hace cada cosa de SoundDS.',
    'ayuda.inicio': 'Toca una canción para empezar donde la dejaste. Se guarda por dónde vas, así que puedes seguir en otro aparato.',
    'ayuda.buscar': 'Escribe al menos dos letras. Busca por título, artista y álbum a la vez.',
    'ayuda.biblioteca': 'Cambia entre carátulas grandes o una lista compacta. Tu elección se guarda para la próxima vez.',
    'ayuda.favoritos': 'Solo tú ves esta lista. Toca el corazón para quitarlo de aquí.',
    'ayuda.vIconos': 'Ver la biblioteca con carátulas grandes',
    'ayuda.vLista': 'Ver la biblioteca como lista compacta',
    'ayuda.player': 'Toca la línea para saltar a otro punto de la canción. ⏮ y ⏭ cambian de tema. En el móvil también mandan los controles de la pantalla de bloqueo.',
    'ayuda.anterior': 'Canción anterior',
    'ayuda.play': 'Reproducir o pausar',
    'ayuda.siguiente': 'Canción siguiente',
    'ayuda.barra': 'Barra de progreso: toca para buscar dentro de la canción',
    'ayuda.perfilPanel': 'Tu cuenta y tus preferencias. El idioma y la vista también se pueden cambiar aquí.',
    'ayuda.cambiarClave': 'Se pide la actual por seguridad. Al guardar, los demás aparatos tendrán que entrar de nuevo.',
    'ayuda.idiomaPanel': 'Cambia el idioma de toda la interfaz',
    'ayuda.bReproductor': 'Reproductor',
    'ayuda.bPerfil': 'Tu cuenta',
    'ayuda.bIdioma': 'Idioma',
    'ayuda.bIdiomaTxt': 'Cambia la interfaz entre Español y Català. La elección se guarda en tu cuenta.',
    'ayuda.configPropia': 'Tu cuenta: contraseña, idioma y vista. Esto es solo tuyo; el panel de Admin es para quien administra la casa.',
    'ayuda.configIntro': 'Solo ve esta pantalla el administrador. Aquí se gestiona todo lo que no es la música.',
    'ayuda.tabUsuarios': 'Añadir, bloquear o cambiar el rol de una cuenta',
    'ayuda.tabCorreo': 'Configurar el correo que envía los códigos de recuperación',
    'ayuda.tabVisual': 'Idioma y vista que verá cada cuenta nueva',
    'ayuda.tabSistema': 'Mantenimiento de los datos de SoundDS',
    'ayuda.usuarios': 'Crea cuentas, cambia su rol y bloquea a quien ya no deba entrar. La contraseña inicial la genera el servidor y se muestra una sola vez.',
    'ayuda.nuUsuario': 'Nombre con el que esa persona entrará (3-24 caracteres)',
    'ayuda.nuCorreo': 'Correo de esa persona, para poder recuperar la contraseña',
    'ayuda.nuRol': 'familiar: solo escucha. admin: además gestiona la configuración',
    'ayuda.nuAyuda': 'El correo es opcional, pero sin él esa persona no podrá recuperar su contraseña sola.',
    'ayuda.tablaAyuda': 'Bloquear no borra la cuenta: solo impide entrar. Un administrador no se puede bloquear a sí mismo.',
    'ayuda.smtpHost': 'Servidor SMTP, por ejemplo smtp.gmail.com',
    'ayuda.smtpHostAyuda': 'Dirección del servidor de correo, por ejemplo smtp.gmail.com.',
    'ayuda.smtpPuerto': 'Puerto del servidor SMTP',
    'ayuda.smtpPuertoAyuda': '587 es el habitual. 465 si el servidor cifra de forma directa.',
    'ayuda.smtpUsuario': 'Cuenta de correo que envía los mensajes',
    'ayuda.smtpUsuarioAyuda': 'Cuenta de correo con la que se envían los mensajes.',
    'ayuda.smtpClave': 'Contraseña de esa cuenta de correo',
    'ayuda.smtpClaveAyuda': 'Se guarda solo en el servidor: nunca se muestra ni viaja al navegador.',
    'ayuda.visual': 'Valores con los que arranca cada cuenta nueva. Cada persona puede cambiarlos después desde su perfil.',
    'ayuda.idiomaDef': 'Idioma inicial de las cuentas nuevas',
    'ayuda.idiomaDefAyuda': 'Español o Català. No cambia cómo estén escritas las canciones.',
    'ayuda.vistaDef': 'Cómo se muestra la biblioteca al entrar',
    'ayuda.vistaDefAyuda': 'Iconos: carátulas grandes. Lista: una fila por canción, mejor con mucha música.',
    'ayuda.sistema': 'Ninguna de estas acciones borra tu música ni tus favoritos.',
    'ayuda.resembrar': 'Volver a añadir los temas de prueba',
    'ayuda.resembrarAyuda': 'Vuelve a añadir los tres temas de prueba si faltan. No toca lo que hayas subido.',
    'ayuda.probarCorreo': 'Mandarte un correo de prueba',
    'ayuda.probarCorreoAyuda': 'Comprueba que el SMTP está bien escrito antes de que alguien necesite recuperar su contraseña.',

    /* --- vista de escucha --- */
    'esc.caratula': 'Carátula',
    'esc.ecualizador': 'Ecualizador',
    'esc.karaoke': 'Karaoke',
    'esc.cargando': 'Cargando letra…',
    'esc.sinLetra': 'Esta canción no tiene letra todavía.',
    'esc.letraLocal': 'Letra guardada en este equipo.',
    'esc.letraInternet': 'Letra encontrada en internet y guardada: la próxima vez no hace falta buscarla.',
    'esc.letraSinTiempos': 'Esta letra no trae tiempos, así que se lee entera sin resaltar la línea.',
    'esc.sinRed': 'No hay conexión para buscar la letra.',
    'esc.letraEjemplo': 'Letra de ejemplo: los tres temas de prueba son melodías generadas y no tienen letra real. En tus canciones se usa la letra verdadera.',
    'ayuda.abrirEscucha': 'Abrir la vista de escucha: carátula, ecualizador y karaoke',
    'ayuda.escCaratula': 'Ver la carátula de la canción en grande',
    'ayuda.escEcualizador': 'Ver las barras moviéndose con el sonido real de la pista',
    'ayuda.escKaraoke': 'Ver la letra sincronizada con la música',
    'ayuda.ecualizador': 'Las barras dibujan el sonido real de la pista que está sonando ahora: cambian con la música, no son una animación fija.',
    'ayuda.escAyuda': 'Las pestañas cambian la vista, y también la cambias tocando la carátula o el ecualizador. En el karaoke, toca una línea para saltar justo a ese punto.'
  },
  ca: {
    'nav.inicio': 'Inici', 'nav.buscar': 'Cercar', 'nav.biblio': 'Biblioteca', 'nav.fav': 'Preferits',
    'buscar.pista': 'Escriu almenys dues lletres per cercar.',
    'buscar.buscando': 'Cercant a casa i a les fonts…',
    'buscar.deCasa': 'A la teva biblioteca',
    'buscar.fragmento': 'fragment de 30 s',
    'buscar.guardar': 'Desar',
    'buscar.sinFuente': 'No hi ha cap font que pugui reproduir aquesta cançó.',
    'ayuda.guardarFicha': 'Desar a la biblioteca: només la fitxa amb les seves dades, no l’àudio',
    'acceso.titulo': 'SoundDS', 'acceso.usuario': 'Usuari', 'acceso.clave': 'Contrasenya',
    'acceso.entrar': 'Entrar', 'acceso.crear': 'Crear compte familiar', 'acceso.olvido': 'He oblidat la contrasenya',
    'registro.titulo': 'Crear compte', 'registro.correo': 'Correu (per recuperar la clau)',
    'registro.crear': 'Crear compte', 'comun.volver': 'Tornar', 'comun.cerrar': 'Tancar',
    'recordar.titulo': 'Recuperar accés', 'recordar.enviar': 'Enviar codi',
    'recordar.codigo': 'Codi rebut', 'recordar.nueva': 'Contrasenya nova',
    'recordar.enviado': 'Si el correu existeix, t’hem enviat un codi.',
    'recordar.cambiar': 'Canviar contrasenya',
    'inicio.sub': 'Seguiu escoltant', 'buscar.ph': 'Cançons, artistes, àlbums…',
    'inicio.toda': 'Veure tota la biblioteca',
    'inicio.reanudar': 'Continuar des de',
    'inicio.sinHistorial': 'Encara no has escoltat res aquí. Toca una cançó per començar.',
    'bib.iconos': 'Icones', 'bib.lista': 'Llista', 'fav.sub': 'Les teves cançons desades',
    'config.titulo': 'Configuració',
    'perfil.cambiarClave': 'Canviar contrasenya', 'perfil.idioma': 'Idioma: Català',
    'perfil.claveActual': 'Contrasenya actual', 'perfil.claveNueva': 'Contrasenya nova',
    'admin.titulo': 'Admin', 'admin.usuarios': 'Usuaris', 'admin.correo': 'Correu',
    'admin.visual': 'Visual', 'admin.sistema': 'Sistema', 'admin.version': 'Versió',
    'admin.thUsuario': 'Usuari', 'admin.thCorreo': 'Correu', 'admin.thRol': 'Rol',
    'admin.thEstado': 'Estat', 'admin.anadir': 'Afegir',
    'admin.nuUsuario': 'Usuari', 'admin.nuCorreo': 'Correu', 'admin.guardar': 'Desar',
    'admin.correoAyuda': 'Servidor SMTP per enviar els codis de recuperació.',
    'admin.smtpHost': 'Servidor', 'admin.smtpPuerto': 'Port',
    'admin.smtpUsuario': 'Usuari', 'admin.smtpClave': 'Contrasenya',
    'admin.idiomaDef': 'Idioma per defecte', 'admin.vistaDef': 'Vista de biblioteca',
    'admin.sistemaAyuda': 'SoundDS manté les seves dades separades de SkateDS.',
    'admin.letrasInternet': 'Cercar lletres per internet',
    'ayuda.letrasInternet': 'Si una cançó no té lletra, se cerca una vegada pel seu títol, artista i durada a lrclib.net (servei lliure i gratuït) i es guarda a l’equip. No viatja el nom de cap usuari ni el seu correu. Desactiva-ho si prefereixes que no surti res de casa.',
    'admin.resembrar': 'Recarregar biblioteca d’exemple',
    'admin.probarCorreo': 'Enviar correu de prova',
    'est.vacio': 'Encara no hi ha res a mostrar.',
    'est.yaEnBiblioteca': 'Ja era a la biblioteca: és la mateixa fitxa.',
    'est.sinResultados': 'Sense resultats.',
    'est.claveCambiada': 'Contrasenya canviada.', 'est.favorito': 'Afegit a preferits.',
    'est.noFavorito': 'Tret de preferits.', 'est.guardado': 'Desat.',
    'err.usuarioClave': 'Usuari o contrasenya incorrectes.',
    'err.sesion': 'La sessió ha caducat. Entra de nou.',
    'err.red': 'No s’ha pogut connectar amb el servidor.',

    /* --- ajuda: què fa cada cosa --- */
    'ayuda.abrir': 'Ajuda: explica què fa cada botó',
    'ayuda.perfil': 'Configuració: canviar contrasenya i idioma',
    'ayuda.config': 'Admin: usuaris, correu i aspecte (només administrador)',
    'ayuda.salir': 'Sortir del teu compte',
    'ayuda.idioma': 'Canviar l’idioma de la interfície',
    'ayuda.cerrar': 'Tancar aquesta finestra',
    'ayuda.titulo': 'Ajuda',
    'ayuda.intro': 'Què fa cada cosa de SoundDS.',
    'ayuda.inicio': 'Toca una cançó per començar on la vas deixar. Es guarda per on vas, així que pots continuar en un altre aparell.',
    'ayuda.buscar': 'Escriu almenys dos lletres. Cerca per títol, artista i àlbum alhora.',
    'ayuda.biblioteca': 'Canvia entre caràtules grans o una llista compacta. La teva elecció es guarda per al proper cop.',
    'ayuda.favoritos': 'Només tu veus aquesta llista. Toca el cor per treure’l d’aquí.',
    'ayuda.vIconos': 'Veure la biblioteca amb caràtules grans',
    'ayuda.vLista': 'Veure la biblioteca com a llista compacta',
    'ayuda.player': 'Toca la línia per saltar a un altre punt de la cançó. ⏮ i ⏭ canvien de tema. Al mòbil també manen els controls de la pantalla de bloqueig.',
    'ayuda.anterior': 'Cançó anterior',
    'ayuda.play': 'Reproduir o pausar',
    'ayuda.siguiente': 'Cançó següent',
    'ayuda.barra': 'Barra de progrés: toca per buscar dins de la cançó',
    'ayuda.perfilPanel': 'El teu compte i les teves preferències. L’idioma i la vista també es poden canviar aquí.',
    'ayuda.cambiarClave': 'Es demana l’actual per seguretat. En desar, els altres aparells hauran d’entrar de nou.',
    'ayuda.idiomaPanel': 'Canvia l’idioma de tota la interfície',
    'ayuda.bReproductor': 'Reproductor',
    'ayuda.bPerfil': 'El teu compte',
    'ayuda.bIdioma': 'Idioma',
    'ayuda.bIdiomaTxt': 'Canvia la interfície entre Español i Català. L’elecció es guarda al teu compte.',
    'ayuda.configPropia': 'El teu compte: contrasenya, idioma i vista. Això és només teu; el panell d’Admin és per a qui administra la casa.',
    'ayuda.configIntro': 'Només ve aquesta pantalla l’administrador. Aquí es gestiona tot el que no és la música.',
    'ayuda.tabUsuarios': 'Afegir, bloquejar o canviar el rol d’un compte',
    'ayuda.tabCorreo': 'Configurar el correu que envia els codis de recuperació',
    'ayuda.tabVisual': 'Idioma i vista que veurà cada compte nou',
    'ayuda.tabSistema': 'Manteniment de les dades de SoundDS',
    'ayuda.usuarios': 'Crea comptes, canvia el rol i bloqueja qui ja no hagi d’entrar. La contrasenya inicial la genera el servidor i es mostra una sola vegada.',
    'ayuda.nuUsuario': 'Nom amb el qual aquesta persona entrarà (3-24 caràcters)',
    'ayuda.nuCorreo': 'Correu d’aquesta persona, per poder recuperar la contrasenya',
    'ayuda.nuRol': 'familiar: només escolta. admin: a més gestiona la configuració',
    'ayuda.nuAyuda': 'El correu és opcional, però sense ell aquesta persona no podrà recuperar la contrasenya sola.',
    'ayuda.tablaAyuda': 'Bloquejar no esborra el compte: només impedeix entrar. Un administrador no es pot bloquejar a si mateix.',
    'ayuda.smtpHost': 'Servidor SMTP, per exemple smtp.gmail.com',
    'ayuda.smtpHostAyuda': 'Adreça del servidor de correu, per exemple smtp.gmail.com.',
    'ayuda.smtpPuerto': 'Port del servidor SMTP',
    'ayuda.smtpPuertoAyuda': '587 és l’habitual. 465 si el servidor xifra de forma directa.',
    'ayuda.smtpUsuario': 'Compte de correu que envia els missatges',
    'ayuda.smtpUsuarioAyuda': 'Compte de correu amb el qual s’envien els missatges.',
    'ayuda.smtpClave': 'Contrasenya d’aquest compte de correu',
    'ayuda.smtpClaveAyuda': 'Es guarda només al servidor: mai es mostra ni viatja al navegador.',
    'ayuda.visual': 'Valors amb els quals arrenca cada compte nou. Cada persona pot canviar-los després des del seu perfil.',
    'ayuda.idiomaDef': 'Idioma inicial dels comptes nous',
    'ayuda.idiomaDefAyuda': 'Español o Català. No canvia com estiguin escrites les cançons.',
    'ayuda.vistaDef': 'Com es mostra la biblioteca en entrar',
    'ayuda.vistaDefAyuda': 'Icones: caràtules grans. Llista: una fila per cançó, millor amb molta música.',
    'ayuda.sistema': 'Cap d’aquestes accions esborra la teva música ni els teus preferits.',
    'ayuda.resembrar': 'Tornar a afegir els temes de prova',
    'ayuda.resembrarAyuda': 'Torna a afegir els tres temes de prova si falten. No toca el que hagis pujat.',
    'ayuda.probarCorreo': 'Enviar-te un correu de prova',
    'ayuda.probarCorreoAyuda': 'Comprova que l’SMTP està ben escrit abans que algú necessiti recuperar la contrasenya.',

    /* --- vista d'escolta --- */
    'esc.caratula': 'Caràtula',
    'esc.ecualizador': 'Equalitzador',
    'esc.karaoke': 'Karaoke',
    'esc.cargando': 'Carregant lletra…',
    'esc.sinLetra': 'Aquesta cançó encara no té lletra.',
    'esc.letraLocal': 'Lletra desada en aquest equip.',
    'esc.letraInternet': 'Lletra trobada per internet i desada: la propera vegada no cal cercar-la.',
    'esc.letraSinTiempos': 'Aquesta lletra no porta temps, així que es llegeix sencera sense ressaltar la línia.',
    'esc.sinRed': 'No hi ha connexió per cercar la lletra.',
    'esc.letraEjemplo': 'Lletra d’exemple: els tres temes de prova són melodies generades i no tenen lletra real. A les teves cançons s’usa la lletra vertadera.',
    'ayuda.abrirEscucha': 'Obrir la vista d’escolta: caràtula, equalitzador i karaoke',
    'ayuda.escCaratula': 'Veure la caràtula de la cançó en gran',
    'ayuda.escEcualizador': 'Veure les barres movent-se amb el so real de la pista',
    'ayuda.escKaraoke': 'Veure la lletra sincronitzada amb la música',
    'ayuda.ecualizador': 'Les barres dibuixen el so real de la pista que està sonant ara: canvien amb la música, no són una animació fixa.',
    'ayuda.escAyuda': 'Les pestanyes canvien la vista, i també la canvies tocant la caràtula o l’equalitzador. Al karaoke, toca una línia per saltar just a eixe punt.'
  }
};

export const IDIOMAS = [{ codigo: 'es', nombre: 'Español' }, { codigo: 'ca', nombre: 'Català' }];

let actual = localStorage.getItem('soundds.idioma') || 'es';

export function idioma() { return actual; }

export function t(clave, porDefecto) {
  const d = TEXTOS[actual] && TEXTOS[actual][clave];
  if (d !== undefined) return d;
  const e = TEXTOS.es && TEXTOS.es[clave];
  return e !== undefined ? e : (porDefecto !== undefined ? porDefecto : clave);
}

export function cambiarIdioma(cod) {
  if (!TEXTOS[cod]) return;
  actual = cod;
  localStorage.setItem('soundds.idioma', cod);
  document.documentElement.lang = cod;
  aplicarTextos();
}

/* Pinta todo lo que lleva data-i18n / data-i18n-ph. Es la misma convención
 * que usa SkateDS, para no inventar otro sistema. */
export function aplicarTextos() {
  document.querySelectorAll('[data-i18n]').forEach(el => {
    el.textContent = t(el.getAttribute('data-i18n'));
  });
  document.querySelectorAll('[data-i18n-ph]').forEach(el => {
    el.placeholder = t(el.getAttribute('data-i18n-ph'));
  });
  /* Tooltip y nombre accesible: en móvil no hay hover, así que el texto del
   * tooltip también es el que lee el lector de pantalla. */
  document.querySelectorAll('[data-i18n-title]').forEach(el => {
    const v = t(el.getAttribute('data-i18n-title'));
    el.title = v;
    el.setAttribute('aria-label', v);
  });
  const sel = document.getElementById('sel-idioma');
  if (sel) sel.value = actual;
  const boton = document.getElementById('perfil-idioma');
  if (boton) boton.textContent = t('perfil.idioma');
}