// Builds a scene as the CPU program does and writes the memory that the GPU kernel would read:
// the Scene struct and the buffers of its Vecs, at their real addresses.
use std::io::Write;

fn region(out: &mut Vec<u8>, name: &str, address: usize, length: usize) {
    out.extend_from_slice(format!("{} {:x} {}\n", name, address, length).as_bytes());
    let bytes = unsafe { std::slice::from_raw_parts(address as *const u8, length) };
    let mut line = String::new();
    for byte in bytes {
        line.push_str(format!("{:02x}", byte).as_str());
    }
    line.push('\n');
    out.extend_from_slice(line.as_bytes());
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let width: u16 = args[2].parse().unwrap();
    let height: u16 = args[3].parse().unwrap();
    let scene = scenes::named(args[1].as_str(), width, height).unwrap();
    let mut out: Vec<u8> = Vec::new();
    out.extend_from_slice(format!("size {} {}\n", width, height).as_bytes());
    let at = &scene as *const optics::Scene as usize;
    region(&mut out, "scene", at, std::mem::size_of::<optics::Scene>());
    // Where the Scene points to its buffers.
    let mut pointers: Vec<usize> = Vec::new();
    for offset in 0..std::mem::size_of::<optics::Scene>() / 8 {
        let word = unsafe { *((at + offset * 8) as *const usize) };
        if word == scene.things.as_ptr() as usize || word == scene.noise.as_ptr() as usize {
            pointers.push(offset * 8);
        }
    }
    out.extend_from_slice(format!("pointers {}", pointers.len()).as_bytes());
    for offset in pointers {
        out.extend_from_slice(format!(" {}", offset).as_bytes());
    }
    out.push(b'\n');
    region(&mut out, "things", scene.things.as_ptr() as usize, scene.things.len() * std::mem::size_of::<optics::Thing>());
    region(&mut out, "noise", scene.noise.as_ptr() as usize, scene.noise.len() * 32);
    let pixels = plain::render(&scene);
    let mut image = String::from("pixels ");
    for p in pixels {
        image.push_str(format!("{:02x}{:02x}{:02x}", p.red, p.green, p.blue).as_str());
    }
    image.push('\n');
    out.extend_from_slice(image.as_bytes());
    std::io::stdout().write_all(&out).unwrap();
}
