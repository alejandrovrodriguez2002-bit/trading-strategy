//! Código de recuperación: la clave de 256 bits más 24 bits de control, en base 32 de Crockford
//! (sin las letras I, L, O ni U) y en grupos de cuatro.

use data_encoding::{Encoding, Specification};
use sha2::{Digest, Sha256};
use std::sync::LazyLock;

pub const KEY_BYTES: usize = 32;
const CHECK_BYTES: usize = 3;

pub type Key = [u8; KEY_BYTES];

static BASE32: LazyLock<Encoding> = LazyLock::new(|| {
    let mut spec = Specification::new();
    spec.symbols.push_str("0123456789ABCDEFGHJKMNPQRSTVWXYZ");
    spec.translate.from.push_str("abcdefghjkmnpqrstvwxyzOoIiLl");
    spec.translate.to.push_str("ABCDEFGHJKMNPQRSTVWXYZ001111");
    spec.ignore.push_str("- \t\r\n");
    spec.encoding().expect("especificación de base 32 válida")
});

fn checksum(key: &[u8]) -> [u8; CHECK_BYTES] {
    let digest = Sha256::digest(key);
    [digest[0], digest[1], digest[2]]
}

pub fn encode(key: &Key) -> String {
    let mut bytes = key.to_vec();
    bytes.extend(checksum(key));
    let text = BASE32.encode(&bytes);
    let groups: Vec<&str> = (0..text.len()).step_by(4).map(|i| &text[i..i + 4]).collect();
    groups.join("-")
}

/// `None` si faltan caracteres o el control no coincide.
pub fn decode(code: &str) -> Option<Key> {
    let bytes = BASE32.decode(code.as_bytes()).ok()?;
    let (key, check) = bytes.split_at_checked(KEY_BYTES)?;
    (check == checksum(key)).then(|| key.try_into().ok())?
}

#[cfg(test)]
mod tests {
    use super::*;

    fn key() -> Key {
        std::array::from_fn(|i| (i * 7 + 3) as u8)
    }

    #[test]
    fn round_trip() {
        let code = encode(&key());
        assert_eq!(code.len(), 56 + 13);
        assert_eq!(decode(&code), Some(key()));
    }

    #[test]
    fn tolerates_how_people_type() {
        let code = encode(&key());
        let typed = code.to_lowercase().replace('-', " ").replace('0', "o").replace('1', "l");
        assert_eq!(decode(&format!("  {typed}\n")), Some(key()));
    }

    #[test]
    fn detects_any_single_wrong_character() {
        let code = encode(&key());
        for (i, original) in code.char_indices().filter(|(_, c)| *c != '-') {
            let wrong = if original == '7' { "8" } else { "7" };
            let mut altered = code.clone();
            altered.replace_range(i..=i, wrong);
            assert_eq!(decode(&altered), None, "posición {i}");
        }
    }

    #[test]
    fn rejects_incomplete_or_foreign_text() {
        let code = encode(&key());
        for bad in ["", "hola", "ñ", &code[..code.len() - 5], &format!("{code}-0000")] {
            assert_eq!(decode(bad), None);
        }
    }
}
