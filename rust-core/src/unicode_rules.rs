//! Labeled rules with precise CPython re case/word/decimal/space semantics.
//! Build-time tables use the same Python Unicode version as the loaded app.
mod props {
    include!(concat!(env!("OUT_DIR"),"/unicode.rs"));
}
pub use props::UNICODE_VERSION;
use props::{WORD,DECIMAL,SPACE,fold};
use std::cmp::Ordering;

fn contains(ranges: &[(u32,u32)], c: char) -> bool {
    let n=c as u32;
    ranges.binary_search_by(|&(lo,hi)| {
        if n<lo { Ordering::Greater } else if n>hi { Ordering::Less } else { Ordering::Equal }
    }).is_ok()
}
fn word(c: char) -> bool {
    if c.is_ascii() { c.is_ascii_alphanumeric() || c=='_' } else { contains(WORD,c) }
}
fn decimal(c: char) -> bool {
    if c.is_ascii() { c.is_ascii_digit() } else if (c as u32)<DECIMAL[1].0 { false } else { contains(DECIMAL,c) }
}
fn whitespace(c: char) -> bool { contains(SPACE,c) }
fn previous(s: &[char], i: usize, p: fn(char)->bool) -> bool {
    i>0 && p(s[i-1])
}
fn at(s: &[char], i: usize, p: fn(char)->bool) -> bool {
    s.get(i).copied().is_some_and(p)
}
fn literal(s: &[char], i: usize, value: &str) -> Option<usize> {
    let mut end=i;
    for expected in value.chars() {
        if fold(*s.get(end)?)!=expected { return None; }
        end+=1;
    }
    Some(end)
}
fn labels(s: &[char], i: usize, values: &[&str]) -> Option<usize> {
    // All label alternatives begin with a word character; exact CPython \b.
    let end=values.iter().find_map(|v| literal(s,i,v))?;
    (!previous(s,i,word)).then_some(end)
}
fn sep(s: &[char], mut i: usize, maximum: usize, age: bool) -> usize {
    for _ in 0..maximum {
        if matches!(s.get(i).copied(),Some(' '|':'|'\t'|'-')) || (!age && s.get(i)==Some(&'№')) { i+=1; }
        else { break; }
    }
    i
}
fn digits(s: &[char], i: usize, n: usize) -> Option<usize> {
    let end=i.checked_add(n)?;
    s.get(i..end)?.iter().copied().all(decimal).then_some(end)
}
fn digit_end(s: &[char], i: usize) -> Option<usize> {
    (!at(s,i,decimal)).then_some(i)
}
fn mandatory_dash(s: &[char], i: usize) -> Option<usize> {
    matches!(s.get(i).copied(),Some(' '|'-')).then_some(i+1)
}
fn optional_dash(s: &[char], i: usize) -> usize {
    mandatory_dash(s,i).unwrap_or(i)
}
/// Only candidate start characters need to execute the label matcher.
/// bit order: SNILS, INN, FIO, birthdate, passport, OMS.
pub fn candidate_mask(c: char) -> u8 {
    match fold(c) {
        'с'|'s' => 1,
        'и'|'i' => 2,
        'ф' => 4,
        'д'|'d' => 8,
        'п' => 16|32,
        'p' => 16,
        'о' => 32,
        _ if decimal(c) => 1,
        _ => 0,
    }
}
pub fn snils(s: &[char], i: usize) -> Option<usize> {
    if previous(s,i,decimal) { return None; }
    if at(s,i,decimal) {
        let a=digits(s,i,3)?;
        let b=digits(s,mandatory_dash(s,a)?,3)?;
        let c=digits(s,mandatory_dash(s,b)?,3)?;
        return digit_end(s,digits(s,mandatory_dash(s,c)?,2)?);
    }
    let end=["снилс","snils"].iter().find_map(|v| literal(s,i,v))?;
    digit_end(s,digits(s,sep(s,end,8,false),11)?)
}
pub fn inn(s: &[char], i: usize) -> Option<usize> {
    let start=sep(s,labels(s,i,&["инн","inn"])?,8,false);
    digits(s,start,12).and_then(|e|digit_end(s,e))
        .or_else(||digits(s,start,10).and_then(|e|digit_end(s,e)))
}
fn name(s: &[char], i: usize) -> Option<usize> {
    if !matches!(s.get(i).copied(),Some('А'..='Я'|'Ё')) { return None; }
    let mut end=i+1;
    for _ in 0..39 {
        if matches!(s.get(end).copied(),Some('а'..='я'|'ё')) { end+=1; }
        else { break; }
    }
    (end>i+1).then_some(end)
}
pub fn fio(s: &[char], i: usize) -> Option<usize> {
    let first=name(s,sep(s,labels(s,i,&["фио","ф.и.о."])?,8,false))?;
    let second=name(s,mandatory_dash(s,first)?)?;
    mandatory_dash(s,second).and_then(|p|name(s,p)).or(Some(second))
}
fn date_separator(s: &[char], i: usize) -> Option<usize> {
    matches!(s.get(i).copied(),Some('.'|'/'|'-')).then_some(i+1)
}
fn day(s: &[char], i: usize) -> Option<usize> {
    let first=s.get(i).copied()?;
    // Alternatives 0?[1-9] | [12]\d | 3[01], each followed by delimiter.
    if matches!(first,'1'..='9') {
        if let Some(end)=date_separator(s,i+1) { return Some(end); }
    }
    let second=s.get(i+1).copied()?;
    let eligible=(first=='0' && matches!(second,'1'..='9'))
        || (matches!(first,'1'|'2') && decimal(second))
        || (first=='3' && matches!(second,'0'|'1'));
    if eligible { date_separator(s,i+2) } else { None }
}
fn month(s: &[char], i: usize) -> Option<usize> {
    let first=s.get(i).copied()?;
    if matches!(first,'1'..='9') {
        if let Some(end)=date_separator(s,i+1) { return Some(end); }
    }
    let second=s.get(i+1).copied()?;
    if (first=='0' && matches!(second,'1'..='9')) || (first=='1' && matches!(second,'0'..='2')) {
        date_separator(s,i+2)
    } else { None }
}
pub fn birthdate(s: &[char], i: usize) -> Option<usize> {
    let start=sep(s,labels(s,i,&["дата рождения","date of birth","dob"])?,8,true);
    let year=month(s,day(s,start)?)?;
    if !s.get(year..year+2).is_some_and(|v| v==['1','9'] || v==['2','0']) { return None; }
    digit_end(s,digits(s,year+2,2)?)
}
pub fn passport(s: &[char], i: usize) -> Option<usize> {
    let end=labels(s,i,&["паспорта","паспорт","passport"])?;
    let a=digits(s,sep(s,end,12,false),2)?;
    let b=digits(s,optional_dash(s,a),2)?;
    digit_end(s,digits(s,optional_dash(s,b),6)?)
}
pub fn oms(s: &[char], i: usize) -> Option<usize> {
    let end=if let Some(mut middle)=labels(s,i,&["полиса","полис"]) {
        let before=middle;
        while at(s,middle,whitespace) { middle+=1; }
        if middle==before { return None; }
        literal(s,middle,"омс")?
    } else { labels(s,i,&["омс"])? };
    let mut end=digits(s,sep(s,end,12,false),4)?;
    for _ in 0..3 { end=digits(s,optional_dash(s,end),4)?; }
    digit_end(s,end)
}

#[cfg(test)]
mod tests {
    use super::*;
    #[test]
    fn exact_unicode_properties() {
        assert!(word('²'));
        assert!(!decimal('²'));
        assert!(decimal('١'));
        assert_eq!(DECIMAL[1].0,0x660);
        assert!(whitespace('\u{1c}'));
        assert!(!word('\u{301}'));
        assert_eq!(literal(&['İ','N','N'],0,"inn"),Some(3));
        assert_eq!(literal(&['ſ','n','İ','l','s'],0,"snils"),Some(5));
    }
}
