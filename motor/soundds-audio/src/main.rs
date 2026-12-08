// SoundDS — ANALIZADOR DE AUDIO (BPM y tonalidad) en Rust.
//
// Para qué: el AutoMix de la cola (mezclar canciones que encajan de tempo y
// tonalidad, como hacen los reproductores grandes) necesita saber el BPM y la
// tonalidad de cada canción. Eso es cálculo «bestia»: espectros, envolvente
// de onsets, autocorrelación, cromas y perfiles de tonalidad. En Rust vuela;
// en Python con numpy iría, pero aquí se hace una vez por canción y se guarda.
//
// Cómo se usa (sin dependencias de nadie: solo la biblioteca estándar):
//
//   soundds-audio --sr 22050 < audio.pcm  > analisis.json
//
// La entrada es PCM mono f32 little-endian por la entrada estándar. Quien
// llama es responsable de DECODIFICAR el audio (ffmpeg, el navegador…): este
// programa no decide formatos, solo hace la cuenta. La salida es JSON:
//
//   {"bpm": 123.4, "confianza_bpm": 0.82,
//    "tonalidad": "F#", "modo": "menor", "confianza_tono": 0.61,
//    "segundos": 30.0, "muestras": 661500}
//
// Si no hay audio suficiente para decidir, se dice qué se pudo y qué no:
// nunca se inventa un número.
//
// Idea tomada de los reproductores que hemos revisado (Wavora, Tsuki…), no
// código: la licencia de esos es GPL y esto está escrito desde cero.

use std::io::{self, Read, Write};

const VENTANA: usize = 2048; // ~93 ms a 22050 Hz: suficiente para graves
const SALTO: usize = 512; // ~23 ms entre análisis: resolución fina de onsets

/// FFT en el sitio (radix-2), para no depender de ninguna caja externa.
/// `re`/`im` entran con los datos y salen transformados.
fn fft(re: &mut Vec<f64>, im: &mut Vec<f64>) {
    let n = re.len();
    if n <= 1 {
        return;
    }
    // inversión de bits
    let mut j = 0usize;
    for i in 1..n {
        let mut bit = n >> 1;
        while j & bit != 0 {
            j ^= bit;
            bit >>= 1;
        }
        j ^= bit;
        if i < j {
            re.swap(i, j);
            im.swap(i, j);
        }
    }
    // mariposas
    let mut len = 2usize;
    while len <= n {
        let ang = -2.0 * std::f64::consts::PI / len as f64;
        let (wr, wi) = (ang.cos(), ang.sin());
        let mut i = 0usize;
        while i < n {
            let (mut cr, mut ci) = (1.0f64, 0.0f64);
            for k in 0..len / 2 {
                let (ur, ui) = (re[i + k], im[i + k]);
                let (vr, vi) = (re[i + k + len / 2], im[i + k + len / 2]);
                let (tr, ti) = (vr * cr - vi * ci, vr * ci + vi * cr);
                re[i + k] = ur + tr;
                im[i + k] = ui + ti;
                re[i + k + len / 2] = ur - tr;
                im[i + k + len / 2] = ui - ti;
                let (nr, ni) = (cr * wr - ci * wi, cr * wi + ci * wr);
                cr = nr;
                ci = ni;
            }
            i += len;
        }
        len <<= 1;
    }
}

/// Envolvente de onsets: cuánto SUBE la energía en cada instante (flujo
/// espectral positivo). Es donde están los golpes: el pie de la canción.
fn envolvente_onsets(pcm: &[f32], sr: u32) -> Vec<f64> {
    let mut env: Vec<f64> = Vec::new();
    let mut anterior: Vec<f64> = vec![0.0; VENTANA / 2 + 1];
    let mut re = vec![0.0; VENTANA];
    let mut im = vec![0.0; VENTANA];
    let mut i = 0usize;
    while i + VENTANA <= pcm.len() {
        for k in 0..VENTANA {
            // ventana de Hann: suaviza los extremos para no inventar energía
            let w = 0.5 - 0.5 * (2.0 * std::f64::consts::PI * k as f64 / VENTANA as f64).cos();
            re[k] = pcm[i + k] as f64 * w;
            im[k] = 0.0;
        }
        fft(&mut re, &mut im);
        let mut flux = 0.0f64;
        for k in 0..=VENTANA / 2 {
            let mag = (re[k] * re[k] + im[k] * im[k]).sqrt();
            let d = mag - anterior[k];
            if d > 0.0 {
                flux += d; // solo lo que SUBE: un descenso no es un golpe
            }
            anterior[k] = mag;
        }
        env.push(flux);
        i += SALTO;
    }
    let _ = sr;
    env
}

/// BPM por autocorrelación de la envolvente de onsets, con interpolación
/// parabólica para no quedarse en el "pixel" del análisis.
fn bpm_desde_onsets(env: &[f64], sr: u32) -> Option<(f64, f64)> {
    if env.len() < 32 {
        return None;
    }
    // quitar la media: si no, la autocorrelación miente
    let media = env.iter().sum::<f64>() / env.len() as f64;
    let x: Vec<f64> = env.iter().map(|v| v - media).collect();
    let fps = sr as f64 / SALTO as f64; // análisis por segundo

    let (min_lag, max_lag) = {
        let lo = (fps * 60.0 / 190.0).round() as usize; // 190 BPM
        let hi = (fps * 60.0 / 60.0).round() as usize; // 60 BPM
        (lo.max(2), hi.min(x.len() / 2))
    };
    if max_lag <= min_lag {
        return None;
    }
    // energía total, para normalizar y poder dar una confianza
    let energia: f64 = x.iter().map(|v| v * v).sum();
    if energia <= 0.0 {
        return None;
    }

    let mut mejor_lag = 0usize;
    let mut mejor_val = f64::MIN;
    let depura = std::env::var("SOUNDDS_AUDIO_DEBUG").is_ok();
    let mut curva: Vec<(usize, f64)> = Vec::new();
    for lag in min_lag..=max_lag {
        let mut s = 0.0;
        for i in 0..(x.len() - lag) {
            s += x[i] * x[i + lag];
        }
        s /= energia.sqrt();
        curva.push((lag, s));
        if s > mejor_val {
            mejor_val = s;
            mejor_lag = lag;
        }
    }
    if depura {
        // la curva de autocorrelación, para poder afinar el algoritmo
        eprintln!("fps={:.2} min_lag={} max_lag={} mejor_lag={} mejor_val={:.4}",
                  fps, min_lag, max_lag, mejor_lag, mejor_val);
        for (l, v) in &curva {
            eprintln!("  lag={:3} bpm={:6.1} val={:.4}", l, 60.0 * fps / *l as f64, v);
        }
    }
    if mejor_lag == 0 {
        return None;
    }
    // interpolación parabólica con los vecinos
    let val = |l: usize| -> f64 {
        if l < min_lag || l > max_lag || l >= x.len() {
            return 0.0;
        }
        let mut s = 0.0;
        for i in 0..(x.len() - l) {
            s += x[i] * x[i + l];
        }
        s / energia.sqrt()
    };
    let (a, b, c) = (val(mejor_lag - 1), mejor_val, val(mejor_lag + 1));
    let desvio = if (a - 2.0 * b + c).abs() > 1e-12 {
        0.5 * (a - c) / (a - 2.0 * b + c)
    } else {
        0.0
    };

    // Evitar la octava grave. Un compás con golpes cada 0,5 s (120 BPM)
    // TAMBIÉN repite cada 1 s (60 BPM): la autocorrelación pica en las dos y
    // sin más se queda con la lenta, que es la que no se oye. Regla de toda
    // la vida: si al DOBLE de velocidad la correlación sigue siendo casi
    // igual, la buena es la rápida.
    let mut lag_final = mejor_lag as f64;
    while lag_final / 2.0 >= min_lag as f64 {
        let lento = val(lag_final.round() as usize);
        // el medio lag casi nunca cae en un número entero (43,07 análisis/s):
        // se mira el mejor de los tres centro±1, no solo el redondeo, que
        // podía caer al lado malo del pico y perder la octava.
        let medio = lag_final / 2.0;
        let centro = medio.round() as i64;
        let mut rapido = 0.0f64;
        for d in -1..=1i64 {
            let l = centro + d;
            if l >= min_lag as i64 && l <= max_lag as i64 {
                rapido = rapido.max(val(l as usize));
            }
        }
        if rapido >= 0.80 * lento {
            lag_final = medio;
        } else {
            break;
        }
    }

    let lag_f = lag_final + desvio.clamp(-0.5, 0.5);
    let bpm = 60.0 * fps / lag_f;
    // confianza: lo alto que es el pico frente a la media de la curva
    let mut suma = 0.0;
    let mut n = 0.0;
    for lag in min_lag..=max_lag {
        suma += val(lag);
        n += 1.0;
    }
    let confianza = if n > 0.0 {
        (b / (suma / n)).clamp(0.0, 1.0)
    } else {
        0.0
    };
    Some((bpm, confianza))
}

/// Croma: la energía repartida en las 12 clases de altura (do, do#, …).
/// Es la firma de la tonalidad.
fn croma(pcm: &[f32], sr: u32) -> Option<Vec<f64>> {
    let mut chr = vec![0.0f64; 12];
    let mut re = vec![0.0; VENTANA];
    let mut im = vec![0.0; VENTANA];
    let mut fotogramas = 0usize;
    let mut i = 0usize;
    while i + VENTANA <= pcm.len() {
        for k in 0..VENTANA {
            let w = 0.5 - 0.5 * (2.0 * std::f64::consts::PI * k as f64 / VENTANA as f64).cos();
            re[k] = pcm[i + k] as f64 * w;
            im[k] = 0.0;
        }
        fft(&mut re, &mut im);
        for k in 1..=VENTANA / 2 {
            let mag = re[k] * re[k] + im[k] * im[k];
            if mag <= 0.0 {
                continue;
            }
            let freq = k as f64 * sr as f64 / VENTANA as f64;
            if freq < 55.0 || freq > 5000.0 {
                continue; // fuera del rango musical útil
            }
            // altura → clase cromática (la 9 es el LA de 440 Hz)
            let clase = (12.0 * (freq / 440.0).log2() + 9.0).round() as i64;
            let clase = ((clase % 12) + 12) % 12;
            chr[clase as usize] += mag;
        }
        fotogramas += 1;
        i += SALTO;
    }
    if fotogramas == 0 {
        return None;
    }
    // normalizar: lo que importa es el REPARTO, no el volumen
    let mx = chr.iter().cloned().fold(0.0, f64::max);
    if mx <= 0.0 {
        return None;
    }
    Some(chr.iter().map(|v| v / mx).collect())
}

const NOTAS: [&str; 12] = [
    "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B",
];

/// Perfiles de Krumhansl-Schmuckler: cómo se reparte la energía en cada
/// tonalidad mayor y menor, según se ha medido en música real.
/// [mayor, menor] por cada una de las 12 tónicas.
const PERFILES: [[f64; 12]; 2] = [
    [
        6.35, 2.23, 3.48, 2.33, 4.38, 4.09, 2.52, 5.19, 2.39, 3.66, 2.29, 2.88,
    ],
    [
        6.33, 2.68, 3.52, 5.38, 2.60, 3.53, 2.54, 4.75, 3.98, 2.69, 3.34, 3.17,
    ],
];

fn tonalidad(chr: &[f64]) -> Option<(&'static str, &'static str, f64)> {
    let mut mejor: Option<(&'static str, &'static str, f64)> = None;
    for modo in 0..2 {
        for tónica in 0..12 {
            let mut co = 0.0;
            let mut na = 0.0;
            let mut nb = 0.0;
            for i in 0..12 {
                let a = chr[i];
                let b = PERFILES[modo][(12 + i - tónica) % 12];
                co += a * b;
                na += a * a;
                nb += b * b;
            }
            if na <= 0.0 || nb <= 0.0 {
                continue;
            }
            let r = co / (na.sqrt() * nb.sqrt());
            let nota = NOTAS[tónica];
            let nombre_modo = if modo == 0 { "mayor" } else { "menor" };
            match mejor {
                Some((_, _, v)) if v >= r => {}
                _ => mejor = Some((nota, nombre_modo, r)),
            }
        }
    }
    mejor
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let mut sr: u32 = 22050;
    let mut i = 1;
    while i < args.len() {
        if args[i] == "--sr" && i + 1 < args.len() {
            if let Ok(v) = args[i + 1].parse::<u32>() {
                sr = v;
            }
            i += 2;
        } else {
            i += 1;
        }
    }

    // PCM f32 little-endian por la entrada estándar
    let mut buf: Vec<u8> = Vec::new();
    if let Err(e) = io::stdin().read_to_end(&mut buf) {
        eprintln!("no pude leer el audio: {}", e);
        std::process::exit(2);
    }
    if buf.len() % 4 != 0 {
        buf.truncate(buf.len() - buf.len() % 4); // trozo a medias: se descarta
    }
    let mut pcm: Vec<f32> = Vec::with_capacity(buf.len() / 4);
    for c in buf.chunks_exact(4) {
        pcm.push(f32::from_le_bytes([c[0], c[1], c[2], c[3]]));
    }
    let segundos = pcm.len() as f64 / sr as f64;

    let mut salida = String::new();
    salida.push_str(&format!(
        "{{\"segundos\": {:.2}, \"muestras\": {}, ",
        segundos,
        pcm.len()
    ));

    let env = envolvente_onsets(&pcm, sr);
    match bpm_desde_onsets(&env, sr) {
        Some((bpm, conf)) => {
            salida.push_str(&format!(
                "\"bpm\": {:.1}, \"confianza_bpm\": {:.2}, ",
                bpm, conf
            ));
        }
        None => salida.push_str("\"bpm\": null, \"confianza_bpm\": 0, "),
    }

    match croma(&pcm, sr).as_deref().and_then(tonalidad) {
        Some((nota, modo, conf)) => {
            salida.push_str(&format!(
                "\"tonalidad\": \"{}\", \"modo\": \"{}\", \"confianza_tono\": {:.2}",
                nota, modo, conf
            ));
        }
        None => salida.push_str("\"tonalidad\": null, \"modo\": null, \"confianza_tono\": 0"),
    }
    salida.push('}');

    println!("{}", salida);
    let _ = io::stdout().flush();
}