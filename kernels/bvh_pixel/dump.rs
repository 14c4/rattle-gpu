//! What the kernel reads for one of upstream's scenes, and the CPU's pixels by the same source. As experiments/bvh_speed/dump.rs, with a tree that is checked.
//!   dump tree SCENE WIDTH HEIGHT                 how many nodes the tree has, or none if it was rejected, and how many things there are
//!   dump memory SCENE WIDTH HEIGHT               the regions, with the addresses that they have here
//!   dump pixels SCENE WIDTH HEIGHT PART PARTS    each pixel whose number is PART modulo PARTS
//! `wrong` in place of `tree` checks trees with one thing wrong in each, and says how many of how many were rejected.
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

fn bytes_in<T>(items: &[T]) -> usize {
    if items.len() > 1 { items.len() * (&items[1] as *const T as usize - &items[0] as *const T as usize) } else { 0 }
}

fn copy(it: &single::Proposal) -> single::Proposal {
    single::Proposal { nodes: it.nodes.clone(), parents: it.parents.clone(), places: it.places.clone() }
}

/// Each lane of the first nodes, changed in five ways that no tree for this scene may have.
fn wrong(things: &[optics::Thing], right: single::Proposal) {
    let solids = single::cast::solids(things);
    let (mut tried, mut rejected) = (0, 0);
    for node in 0..right.nodes.len().min(50) {
        for lane in 0..single::WIDTH {
            let it = right.nodes[node][lane];
            if it.link % 4 == single::NOTHING {
                continue;
            }
            for way in 0..5 {
                let mut changed = it;
                if way == 0 {
                    // Nothing leads to what is there.
                    changed.link = single::NOTHING;
                } else if way == 1 {
                    // The next node or thing.
                    changed.link = it.link + 4;
                } else if way == 2 {
                    // A box that is a little too small on one side.
                    let x = it.bounds.low.x.one();
                    changed.bounds.low.x = lanes::Floats::all(x + 0.0001);
                } else if way == 3 {
                    // And on another.
                    let z = it.bounds.high.z.one();
                    changed.bounds.high.z = lanes::Floats::all(z - 0.0001);
                } else {
                    // A block for a ball, and so on.
                    changed.link = it.link / 4 * 4 + (it.link % 4 + 1) % 3;
                }
                let mut proposal = copy(&right);
                proposal.nodes[node][lane] = changed;
                tried += 1;
                if single::Tree::sealed(proposal, &solids).nodes.is_empty() {
                    rejected += 1;
                }
            }
        }
    }
    println!("{} {}", rejected, tried);
    // A proposal has to be used up.
    let single::Proposal { nodes: _nodes, parents: _parents, places: _places } = right;
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let (width, height): (u16, u16) = (args[3].parse().unwrap(), args[4].parse().unwrap());
    let scene = scenes::named(args[2].as_str(), width, height).unwrap();
    let propose = builder::propose(&scene.things);
    if args[1].as_str() == "wrong" {
        wrong(&scene.things, propose);
        return;
    }
    let world = single::World::new(scene, propose);
    if args[1].as_str() == "tree" {
        println!("{} {}", world.tree.nodes.len(), world.scene.things.len());
        return;
    }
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
    let mut buffers: Vec<(&'static str, usize, usize)> = vec![
        ("things", scene.things.as_ptr() as usize, scene.things.len() * std::mem::size_of::<optics::Thing>()),
        ("solids", world.solids.as_ptr() as usize, world.solids.len() * std::mem::size_of::<single::cast::Solid>()),
        ("surfaces", world.surfaces.as_ptr() as usize, bytes_in(&world.surfaces)),
        ("noise", scene.noise.as_ptr() as usize, scene.noise.len() * 32),
    ];
    buffers.push(("nodes", world.tree.nodes.as_ptr() as usize, world.tree.nodes.len() * std::mem::size_of::<[single::Branch; single::WIDTH]>()));
    let mut places = String::new();
    let mut count = 0;
    for (begin, length) in [
        (scene as *const optics::Scene as usize - at, std::mem::size_of::<optics::Scene>()),
        (&world.solids as *const _ as usize - at, 24),
        (&world.surfaces as *const _ as usize - at, 24),
        (&world.tree as *const _ as usize - at, std::mem::size_of::<single::Tree>()),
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
