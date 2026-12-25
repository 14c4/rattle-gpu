// The memory that the kernel reads for one of upstream's scenes, and the CPU's pixels by the same kernel, as launcher/gpu_run and
// tools/ptxsim.py read them. As tests/scene_dump/main.rs, but for a `World`.
//   dump SCENE WIDTH HEIGHT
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

fn bytes_in<T>(items: &[T]) -> usize {
    if items.len() > 1 { items.len() * (&items[1] as *const T as usize - &items[0] as *const T as usize) } else { 0 }
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let (width, height): (u16, u16) = (args[2].parse().unwrap(), args[3].parse().unwrap());
    let world = single::World::new(scenes::named(args[1].as_str(), width, height).unwrap());
    let scene = &world.scene;
    let mut out: Vec<u8> = Vec::new();
    out.extend_from_slice(format!("size {} {}\n", width, height).as_bytes());
    let (at, size) = (&world as *const single::World as usize, std::mem::size_of::<single::World>());
    region(&mut out, "world", at, size);
    // Where it points to the buffers of its Vecs. A number in the table of sines could look like a pointer, so that isn't searched.
    let buffers = [scene.things.as_ptr() as usize, scene.noise.as_ptr() as usize, world.solids.as_ptr() as usize, world.surfaces.as_ptr() as usize];
    let mut pointers: Vec<usize> = Vec::new();
    for (begin, length) in [(scene as *const optics::Scene as usize - at, std::mem::size_of::<optics::Scene>()), (&world.solids as *const _ as usize - at, 24), (&world.surfaces as *const _ as usize - at, 24)] {
        for word_at in 0..length / 8 {
            let offset = begin + word_at * 8;
            let word = unsafe { *((at + offset) as *const usize) };
            if buffers.contains(&word) {
                pointers.push(offset);
            }
        }
    }
    out.extend_from_slice(format!("pointers {}", pointers.len()).as_bytes());
    for offset in pointers {
        out.extend_from_slice(format!(" {}", offset).as_bytes());
    }
    out.push(b'\n');
    region(&mut out, "things", scene.things.as_ptr() as usize, scene.things.len() * std::mem::size_of::<optics::Thing>());
    region(&mut out, "solids", buffers[2], bytes_in(&world.solids));
    region(&mut out, "surfaces", buffers[3], bytes_in(&world.surfaces));
    region(&mut out, "noise", scene.noise.as_ptr() as usize, scene.noise.len() * 32);
    let mut image = String::from("pixels ");
    for at in 0..width as u32 * height as u32 {
        let p = single::pixel_kernel(&world, at);
        image.push_str(format!("{:02x}{:02x}{:02x}", p.red, p.green, p.blue).as_str());
    }
    image.push('\n');
    out.extend_from_slice(image.as_bytes());
    std::io::stdout().write_all(&out).unwrap();
}
