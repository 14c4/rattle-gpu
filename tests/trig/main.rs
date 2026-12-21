// Prints f64::sin_cos for angles that take the large-argument reduction (128-bit arithmetic).
fn main() {
    let angles: [f64; 8] = [1.0e300, 123456789.0, 1.0e22, 5.0e15, 3.0e9, 1.0e100, 7.5e200, 0.5];
    for a in angles {
        let (s, c) = a.sin_cos();
        println!("{:016x} {:016x} {:016x}", a.to_bits(), s.to_bits(), c.to_bits());
    }
}
