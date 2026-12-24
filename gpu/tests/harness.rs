//! For gpu/test.py. `layout` prints how Rattle lays out a scene, with the CPU's picture of it. `render` renders the scene
//! by `render_gpu`, on whichever driver it finds.
//!
//!   harness layout|render SCENE        where SCENE is sample, bare (with no things) or empty (with no pixels)

use optics::{Camera, Color, Point, Scene, Shape, Sun, Thing};

fn at(x: i16, y: i16, z: i16) -> Point {
    Point { x, y, z }
}

fn rgb(red: u8, green: u8, blue: u8) -> Color {
    Color { red, green, blue }
}

/// No number is 0 and none stands twice in one struct, so that no two fields can change places unseen.
fn named(name: &str) -> Scene {
    let mut things = Vec::with_capacity(7);
    if name != "bare" {
        let ball = Shape::Ball { center: at(-2111, 1013, -997), radius: 4099 };
        let block = Shape::Block { low: at(-7001, -9007, -5003), high: at(6007, -4001, 4507) };
        let mirror = Shape::Ball { center: at(5501, 2503, -3001), radius: 3307 };
        things.push(Thing { shape: ball, color: rgb(211, 151, 83), gloss: 91, glow: rgb(7, 11, 19) });
        things.push(Thing { shape: block, color: rgb(113, 193, 57), gloss: 23, glow: rgb(3, 5, 2) });
        things.push(Thing { shape: mirror, color: rgb(239, 229, 227), gloss: 251, glow: rgb(1, 9, 4) });
    }
    let mut noise = Vec::with_capacity(9);
    for i in 0..5u16 {
        let mut throw = [0u16; 16];
        for j in 0..16u16 {
            throw[j as usize] = (i * 16 + j + 1) * 811;
        }
        noise.push(throw);
    }
    Scene {
        things,
        sun: Sun { center: at(-9001, 16111, 15013), radius: 517, color: rgb(201, 173, 131) },
        sky: rgb(61, 97, 157),
        camera: Camera {
            eye: at(301, 702, 24575),
            corner: at(-8191, 8190, -16381),
            right: at(16377, 263, 523),
            down: at(-519, -16373, 1031),
        },
        width: if name == "empty" { 0 } else { 3 },
        height: 2,
        noise,
    }
}

fn hex(address: usize, length: usize) -> String {
    let mut text = String::new();
    for byte in unsafe { std::slice::from_raw_parts(address as *const u8, length) } {
        text.push_str(format!("{:02x}", byte).as_str());
    }
    text
}

/// Prints where a field is in its region, and its size.
fn field<T>(region: &str, start: usize, name: &str, value: &T) {
    let offset = value as *const T as usize - start;
    println!("field {} {} {} {}", region, name, offset, std::mem::size_of::<T>());
}

fn point(region: &str, start: usize, name: &str, p: &Point) {
    field(region, start, format!("{}.x", name).as_str(), &p.x);
    field(region, start, format!("{}.y", name).as_str(), &p.y);
    field(region, start, format!("{}.z", name).as_str(), &p.z);
}

fn color(region: &str, start: usize, name: &str, c: &Color) {
    field(region, start, format!("{}.red", name).as_str(), &c.red);
    field(region, start, format!("{}.green", name).as_str(), &c.green);
    field(region, start, format!("{}.blue", name).as_str(), &c.blue);
}

/// A Vec's fields are private. This finds the word that has its address, or its length.
fn word(start: usize, name: &str, value: usize) {
    for offset in 0..std::mem::size_of::<Scene>() / 8 {
        if unsafe { *((start + offset * 8) as *const usize) } == value {
            println!("field scene {} {} 8", name, offset * 8);
        }
    }
}

fn layout(scene: &Scene) {
    let start = scene as *const Scene as usize;
    println!("region scene {}", hex(start, std::mem::size_of::<Scene>()));
    word(start, "things.pointer", scene.things.as_ptr() as usize);
    word(start, "things.length", scene.things.len());
    word(start, "noise.pointer", scene.noise.as_ptr() as usize);
    word(start, "noise.length", scene.noise.len());
    point("scene", start, "sun.center", &scene.sun.center);
    field("scene", start, "sun.radius", &scene.sun.radius);
    color("scene", start, "sun.color", &scene.sun.color);
    color("scene", start, "sky", &scene.sky);
    point("scene", start, "camera.eye", &scene.camera.eye);
    point("scene", start, "camera.corner", &scene.camera.corner);
    point("scene", start, "camera.right", &scene.camera.right);
    point("scene", start, "camera.down", &scene.camera.down);
    field("scene", start, "width", &scene.width);
    field("scene", start, "height", &scene.height);
    let start = scene.things.as_ptr() as usize;
    println!("region things {}", hex(start, scene.things.len() * std::mem::size_of::<Thing>()));
    for i in 0..scene.things.len() {
        let thing = &scene.things[i];
        let name = format!("{}", i);
        match &thing.shape {
            Shape::Ball { center, radius } => {
                point("things", start, format!("{}.center", name).as_str(), center);
                field("things", start, format!("{}.radius", name).as_str(), radius);
            }
            Shape::Block { low, high } => {
                point("things", start, format!("{}.low", name).as_str(), low);
                point("things", start, format!("{}.high", name).as_str(), high);
            }
        }
        color("things", start, format!("{}.color", name).as_str(), &thing.color);
        field("things", start, format!("{}.gloss", name).as_str(), &thing.gloss);
        color("things", start, format!("{}.glow", name).as_str(), &thing.glow);
    }
    println!("region noise {}", hex(scene.noise.as_ptr() as usize, scene.noise.len() * 32));
    println!("field noise all 0 {}", scene.noise.len() * 32);
}

fn show(pixels: &Vec<Color>) {
    let mut text = String::from("pixels ");
    for p in pixels {
        text.push_str(format!("{:02x}{:02x}{:02x}", p.red, p.green, p.blue).as_str());
    }
    println!("{}", text);
}

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let scene = named(args[2].as_str());
    if args[1] == "layout" {
        layout(&scene);
        show(&plain_gpu::render(&scene));
    } else {
        show(&gpu::render_gpu(&scene));
    }
}
