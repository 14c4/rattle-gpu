// A bilateral filter: it smooths an image's noise and keeps its edges, by averaging each pixel with
// its neighbors and trusting those less that are far away or of another color.
//
// `filter` is the map kernel. `main` prints dumps of its input and the CPU's results, as
// tests/kernels/main.rs does. The input is the ray tracer's picture, golden/stairs_320x240_cpu.ppm on
// standard input: with no argument every fifth pixel, so 64x48, and with `full` all of it.

use std::io::Read;

pub struct Image {
    pixels: Vec<[u8; 3]>,
    width: u32,
    height: u32,
    /// How far to look, in pixels, and how much distance and color matter.
    reach: i32,
    distance_scale: f32,
    color_scale: f32,
    /// Fills what would be padding, which `dump` couldn't read.
    _unused: u32,
}

impl Image {
    /// A pixel's color, from 0 to 1. Past an edge it is the edge's.
    fn at(&self, x: i32, y: i32) -> [f32; 3] {
        let x = x.clamp(0, self.width as i32 - 1) as usize;
        let y = y.clamp(0, self.height as i32 - 1) as usize;
        self.pixels[y * self.width as usize + x].map(|part| part as f32 / 255.0)
    }
}

pub fn filter(image: &Image, at: u32) -> [u8; 3] {
    let (x, y) = ((at % image.width) as i32, (at / image.width) as i32);
    let center = image.at(x, y);
    let mut sum = [0.0f32; 3];
    let mut total = 0.0f32;
    for dy in -image.reach..=image.reach {
        for dx in -image.reach..=image.reach {
            let color = image.at(x + dx, y + dy);
            let distance = (dx * dx + dy * dy) as f32;
            let difference: f32 = color.iter().zip(center.iter()).map(|(a, b)| (a - b) * (a - b)).sum();
            let weight = (-distance * image.distance_scale - difference * image.color_scale).exp();
            for part in 0..3 {
                sum[part] += weight * color[part];
            }
            total += weight;
        }
    }
    sum.map(|part| (part / total * 255.0).round() as u8)
}

/// Every `step`th pixel of a 320x240 picture, from a .ppm file's bytes. With no bytes, as in Rattle's
/// interpreter, which has no standard input, a made-up picture: a noisy edge, 16x12.
fn picture(file: &[u8], step: usize) -> Image {
    if file.is_empty() {
        let mut pixels = Vec::new();
        for at in 0..16 * 12u32 {
            let noise = (at.wrapping_mul(2654435761) >> 27) as u8;
            let base = if at % 16 + at / 16 < 14 { 40 } else { 190 };
            pixels.push([base + noise, base, base + 31 - noise]);
        }
        return image(pixels, 16, 12);
    }
    let start = file.len() - 320 * 240 * 3;
    let mut pixels = Vec::new();
    for y in 0..240 / step {
        for x in 0..320 / step {
            let at = start + (y * step * 320 + x * step) * 3;
            pixels.push([file[at], file[at + 1], file[at + 2]]);
        }
    }
    image(pixels, (320 / step) as u32, (240 / step) as u32)
}

fn image(pixels: Vec<[u8; 3]>, width: u32, height: u32) -> Image {
    Image { pixels, width, height, reach: 2, distance_scale: 0.125, color_scale: 30.0, _unused: 0 }
}

fn hex(out: &mut Vec<u8>, bytes: &[u8]) {
    let digits = b"0123456789abcdef";
    for byte in bytes {
        out.push(digits[(*byte >> 4) as usize]);
        out.push(digits[(*byte & 15) as usize]);
    }
}

fn dump(name: &str, image: &Image) {
    // The buffer's address changes from run to run, so the dump has a fixed one in its place.
    let length = image.pixels.len() * 3;
    let words = std::mem::size_of::<Image>() / 8;
    let mut context = Vec::new();
    let mut pointer = 0;
    for i in 0..words {
        let word = unsafe { *(image as *const Image as *const u64).add(i) };
        let word = if word == image.pixels.as_ptr() as u64 {
            pointer = i * 8;
            0x20000
        } else {
            word
        };
        hex(&mut context, &word.to_le_bytes());
    }
    let mut pixels = Vec::new();
    hex(&mut pixels, unsafe { std::slice::from_raw_parts(image.pixels.as_ptr() as *const u8, length) });
    let mut results = Vec::new();
    for at in 0..image.width * image.height {
        hex(&mut results, &filter(image, at));
    }
    println!("kernel {} {} u8*3", name, image.width * image.height);
    println!("size {} {}", image.width, image.height);
    println!("context 10000 {}\n{}", words * 8, str::from_utf8(&context).unwrap());
    println!("pointers 1 {}", pointer);
    println!("buffer 20000 {}\n{}", length, str::from_utf8(&pixels).unwrap());
    println!("results {}", str::from_utf8(&results).unwrap());
}

fn main() {
    let full = std::env::args().nth(1).is_some_and(|word| word == "full");
    let mut file = Vec::new();
    std::io::stdin().read_to_end(&mut file).unwrap();
    dump("filter", &picture(&file, if full { 1 } else { 5 }));
}
