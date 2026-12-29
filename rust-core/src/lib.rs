//! CybShield's dependency-free PII pattern core. Text is already normalized
//! by the caller. Only counts and code-point offsets are returned.
#![forbid(unsafe_op_in_unsafe_fn)]

const MAX_CHARS: usize = 2_000_000;
const MAX_BYTES: usize = MAX_CHARS * 4;
mod unicode_rules;
const MIN_LENGTHS: [usize; 9] = [5, 11, 16, 14, 13, 8, 11, 17, 19];
const MAX_SPANS: usize = 200_000;
type Span = [u32; 2];

fn digit(b: u8) -> bool { b.is_ascii_digit() }
fn domain(b: u8) -> bool { b.is_ascii_alphanumeric() || b == b'-' }
fn local(b: u8) -> bool { domain(b) || matches!(b, b'.' | b'_' | b'%' | b'+') }
fn at(b: &[u8], i: usize, p: fn(u8) -> bool) -> bool {
    b.get(i).copied().is_some_and(p)
}
fn run(b: &[u8], i: usize, max: usize, p: fn(u8) -> bool) -> usize {
    b[i..].iter().take(max).take_while(|c| p(**c)).count()
}
fn exact_digits(b: &[u8], start: usize, n: usize) -> Option<usize> {
    let end = start.checked_add(n)?;
    b.get(start..end)?.iter().all(|c| digit(*c)).then_some(end)
}
fn separator(b: &[u8], i: usize) -> usize {
    if matches!(b.get(i).copied(), Some(b' ' | b'-')) { i + 1 } else { i }
}

fn email(b: &[u8], start: usize) -> Option<usize> {
    // Python ASCII lookbehind and maximal greedy local part.
    if start > 0 && at(b, start - 1, local) { return None; }
    let n = run(b, start, 64, local);
    if n == 0 || b.get(start + n) != Some(&b'@') { return None; }
    let mut end = start + n + 1;
    let n = run(b, end, 63, domain);
    if n == 0 { return None; }
    end += n;
    // At least one suffix is required. Greedy repetitions can backtrack to a
    // preceding valid suffix if the last suffix exceeds the allowed length.
    let mut best = None;
    for _ in 0..5 {
        if b.get(end) != Some(&b'.') { break; }
        let n = run(b, end + 1, 63, domain);
        if n == 0 { break; }
        end += 1 + n;
        if !at(b, end, domain) { best = Some(end); } else { break; }
    }
    best
}
fn phone(b: &[u8], start: usize) -> Option<usize> {
    if start > 0 && at(b, start - 1, digit) { return None; }
    let mut end = if b[start..].starts_with(b"+7") {
        start + 2
    } else if b.get(start) == Some(&b'8') {
        start + 1
    } else { return None; };
    end = separator(b, end);
    if b.get(end) == Some(&b'(') {
        end = exact_digits(b, end + 1, 3)?;
        if b.get(end) != Some(&b')') { return None; }
        end += 1;
    } else {
        end = exact_digits(b, end, 3)?;
    }
    for n in [3, 2, 2] { end = exact_digits(b, separator(b, end), n)?; }
    (!at(b, end, digit)).then_some(end)
}
fn card(b: &[u8], start: usize) -> Option<usize> {
    if start > 0 && at(b, start - 1, digit) { return None; }
    let mut end = exact_digits(b, start, 4)?;
    for _ in 0..3 { end = exact_digits(b, separator(b, end), 4)?; }
    (!at(b, end, digit)).then_some(end)
}
fn luhn(b: &[u8]) -> bool {
    let mut digits = b.iter().copied().filter(|c| digit(*c)).rev();
    let first = match digits.next() { Some(d) => d, None => return false };
    let mut nonuniform = false;
    let mut total = u32::from(first - b'0');
    let mut n = 1;
    for d in digits {
        nonuniform |= d != first;
        let mut value = u32::from(d - b'0');
        if n % 2 == 1 { value *= 2; if value > 9 { value -= 9; } }
        total += value;
        n += 1;
    }
    n == 16 && nonuniform && total % 10 == 0
}

fn codepoints(bytes: &[u8]) -> usize {
    bytes.iter().filter(|b| **b & 0xC0 != 0x80).count()
}

// Each rule exactly mimics non-overlapping Python finditer semantics. In
// particular, an invalid Luhn match consumes its *entire* syntactic card span.
fn scan(text: &str, mut output: Option<&mut [Span]>) -> Option<[u32; 9]> {
    let b = text.as_bytes();
    if b.len() > MAX_BYTES || codepoints(b) > MAX_CHARS { return None; }
    let rules: [fn(&[u8], usize) -> Option<usize>; 3] = [email, phone, card];
    let mut counts = [0; 9];
    let mut written = 0;
    for (rule_idx, rule) in rules.into_iter().enumerate() {
        let mut i = 0;
        let (mut prev_byte, mut prev_cp) = (0, 0);
        while i + MIN_LENGTHS[rule_idx] <= b.len() {
            if let Some(end) = rule(b, i) {
                if rule_idx != 2 || luhn(&b[i..end]) {
                    counts[rule_idx] += 1;
                    if let Some(ref mut spans) = output {
                        // Matches always have ASCII endpoints. Count Unicode
                        // offsets over disjoint slices rather than rescanning.
                        let start_cp = prev_cp + codepoints(&b[prev_byte..i]);
                        let end_cp = start_cp + end - i;
                        *spans.get_mut(written)? = [start_cp as u32, end_cp as u32];
                        written += 1;
                        prev_byte = end;
                        prev_cp = end_cp;
                    }
                }
                i = end;
            } else {
                i += 1;
            }
        }
    }
    // The UTF-8 input is already bounded; this vector is at most 8 MiB.
    // Unicode match offsets are indices in this code-point array, not bytes.
    let chars: Vec<char> = text.chars().collect();
    let unicode: [fn(&[char], usize) -> Option<usize>; 6] = [
        unicode_rules::snils, unicode_rules::inn, unicode_rules::fio,
        unicode_rules::birthdate, unicode_rules::passport, unicode_rules::oms,
    ];
    // One Unicode traversal; avoid six full scans of large no-match text.
    // Separate end positions preserve non-overlap independently per rule.
    let mut next = [0usize;6];
    let mut grouped: [Vec<Span>;6] = std::array::from_fn(|_| Vec::new());
    let mut unicode_written=0usize;
    for (i,c) in chars.iter().copied().enumerate() {
        let mut mask=unicode_rules::candidate_mask(c);
        while mask!=0 {
            let rule_idx=mask.trailing_zeros() as usize;
            mask&=mask-1;
            if i<next[rule_idx] || i+MIN_LENGTHS[rule_idx+3]>chars.len() { continue; }
            if let Some(end)=unicode[rule_idx](&chars,i) {
                counts[rule_idx+3]+=1;
                next[rule_idx]=end;
                if let Some(ref spans)=output {
                    if written+unicode_written>=spans.len() { return None; }
                    grouped[rule_idx].push([i as u32,end as u32]);
                    unicode_written+=1;
                }
            }
        }
    }
    if let Some(spans)=output {
        for rule_spans in grouped {
            let end=written+rule_spans.len();
            spans.get_mut(written..end)?.copy_from_slice(&rule_spans);
            written=end;
        }
    }
    Some(counts)
}

#[no_mangle]
pub extern "C" fn cybshield_pii_abi_version() -> u32 { 2 }

#[no_mangle]
pub extern "C" fn cybshield_pii_unicode_version() -> u32 { unicode_rules::UNICODE_VERSION }

/// Count (email, phone, Luhn card, SNILS, INN, FIO, birthdate, passport, OMS) and optionally fill code-point spans.
/// Return 0 on success; 1 for invalid UTF-8/length/shape/insufficient capacity.
/// Counts are only copied on total success. The caller must ignore partial spans on error.
///
/// # Safety
/// Caller must supply a readable input buffer of len bytes, a writable
/// nonoverlapping counts array of 9 u32s, and either a null spans pointer and
/// cap 0 or a writable nonoverlapping spans array of cap pairs. All buffers
/// remain live for the duration of this synchronous call.
#[no_mangle]
pub unsafe extern "C" fn cybshield_pii_scan(
    data: *const u8, len: usize, counts: *mut u32, spans: *mut Span, cap: usize,
) -> u32 {
    if data.is_null() || counts.is_null() || len > MAX_BYTES ||
        cap > MAX_SPANS || (spans.is_null() && cap != 0) { return 1; }
    // SAFETY: the C caller satisfies the buffer contract above; Rust checks
    // lengths, UTF-8, and every write within those declared bounds.
    let bytes = unsafe { std::slice::from_raw_parts(data, len) };
    let Ok(s) = std::str::from_utf8(bytes) else { return 1; };
    let out = if spans.is_null() { None } else {
        Some(unsafe { std::slice::from_raw_parts_mut(spans, cap) })
    };
    let Some(result) = scan(s, out) else { return 1; };
    unsafe { std::ptr::copy_nonoverlapping(result.as_ptr(), counts, 9); }
    0
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_ascii_and_codepoint_spans() {
        let s = "😀я a@b.c +7 (900) 000-00-00 4111 1111 1111 1111";
        let mut ranges = [[0;2];3];
        assert_eq!(scan(s, Some(&mut ranges)), Some([1,1,1,0,0,0,0,0,0]));
        assert_eq!(&ranges[0], &[3,8]);
        let chars: Vec<char> = s.chars().collect();
        assert_eq!(ranges.iter().map(|[a,b]| chars[*a as usize..*b as usize].iter().collect::<String>()).collect::<Vec<_>>(),
                   ["a@b.c", "+7 (900) 000-00-00", "4111 1111 1111 1111"]);
    }
    #[test]
    fn invalid_and_overlap_boundaries() {
        assert_eq!(scan("0+79000000000 8(900)0000000 4111111111111112 0000000000000000", None).unwrap()[..3], [0,1,0]);
        assert_eq!(scan("x@a.b.c.", None), Some([1,0,0,0,0,0,0,0,0]));
        assert_eq!(scan("1234 5678 9012 3456 4111 1111 1111 1111", None), Some([0,0,1,0,0,0,0,0,0]));
        assert_eq!(scan("a@b.c", Some(&mut [])), None);
    }
    #[test]
    fn abi_failure_keeps_counts() {
        let mut counts = [7u32;9];
        let bad = [0xffu8];
        assert_eq!(unsafe { cybshield_pii_scan(bad.as_ptr(), 1, counts.as_mut_ptr(), std::ptr::null_mut(), 0) }, 1);
        assert_eq!(counts, [7;9]);
    }
}
