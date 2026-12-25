// The CPU's pixels of one of upstream's scenes, by the unproven kernel: "pixels HEX", as in a scene dump.
fn main() {
    let args: Vec<String> = std::env::args().collect();
    let (width, height): (u16, u16) = (args[2].parse().unwrap(), args[3].parse().unwrap());
    let scene = scenes::named(args[1].as_str(), width, height).unwrap();
    let mut line = String::from("pixels ");
    for at in 0..width as u32 * height as u32 {
        let c = speed::pixel(&scene, at);
        line.push_str(format!("{:02x}{:02x}{:02x}", c.red, c.green, c.blue).as_str());
    }
    println!("{}", line);
}
