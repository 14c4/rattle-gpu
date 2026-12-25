//! What a kernel reads for one of upstream's scenes, and the CPU's pixels by the same source. As kernels/f32_pixel/dump.rs, with a tree.
//!   dump memory SCENE WIDTH HEIGHT               the regions, with the addresses that they have here
//!   dump pixels SCENE WIDTH HEIGHT PART PARTS    each pixel whose number is PART modulo PARTS
use std::io::Write;

fn region(out: &mut Vec<u8>, name: &str, address: usize, length: usize) {
    out.extend_from_slice(format!("{} {:x} {}\n", name, address, length).as_bytes());
    let digits = b"0123456789abcdef";
    let bytes = unsafe { std::slice::from_raw_parts(address as *const u8, length) };
    for byte in bytes {
        out.push(digits[(*byte >> 4) as usize]);
        out.push(digits[(*byte & 15) as usize]);
    }
    out.push(b'\n');
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let (width, height): (u16, u16) = (args[3].parse().unwrap(), args[4].parse().unwrap());
    let world = single::World::new(scenes::named(args[2].as_str(), width, height).unwrap(), builder::build);
    let mut out: Vec<u8> = Vec::new();
    if args[1].as_str() == "pixels" {
        let (part, parts): (u32, u32) = (args[5].parse().unwrap(), args[6].parse().unwrap());
        for at in 0..width as u32 * height as u32 {
            if at % parts == part {
                let p = single::pixel_kernel(&world, at);
                out.extend_from_slice(format!("{:02x}{:02x}{:02x}\n", p.red, p.green, p.blue).as_bytes());
            }
        }
        std::io::stdout().write_all(&out).unwrap();
        return;
    }
    let scene = &world.scene;
    let at = &world as *const single::World as usize;
    region(&mut out, "world", at, std::mem::size_of::<single::World>());
    // Where it points to the buffers of its Vecs. A number in the table of sines could look like a pointer, so that isn't searched.
    let mut buffers = vec![
        ("things", scene.things.as_ptr() as usize, scene.things.len() * std::mem::size_of::<optics::Thing>()),
        ("solids", world.solids.as_ptr() as usize, world.solids.len() * std::mem::size_of::<single::cast::Solid>()),
        ("surfaces", world.surfaces.as_ptr() as usize, world.surfaces.len() * std::mem::size_of::<single::surfaces::Surfaces>()),
        ("noise", scene.noise.as_ptr() as usize, scene.noise.len() * 32),
    ];
    for it in builder::regions(&world.tree) {
        buffers.push(it);
    }
    let mut places = String::new();
    let mut count = 0;
    for (begin, length) in [
        (scene as *const optics::Scene as usize - at, std::mem::size_of::<optics::Scene>()),
        (&world.solids as *const _ as usize - at, 24),
        (&world.surfaces as *const _ as usize - at, 24),
        (&world.tree as *const _ as usize - at, std::mem::size_of::<single::tree::Tree>()),
    ] {
        for word_at in 0..length / 8 {
            let offset = begin + word_at * 8;
            let word = unsafe { *((at + offset) as *const usize) };
            for (_, address, size) in &buffers {
                if *size > 0 && word == *address {
                    places.push_str(format!(" {}", offset).as_str());
                    count += 1;
                }
            }
        }
    }
    out.extend_from_slice(format!("pointers {}{}\n", count, places).as_bytes());
    for (name, address, size) in &buffers {
        if *size > 0 {
            region(&mut out, *name, *address, *size);
        }
    }
    std::io::stdout().write_all(&out).unwrap();
}
