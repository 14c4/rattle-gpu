//! UNPROVEN as used here. The tree is the one that upstream's `fast` builds, which has a proof there.

use single::cast::Solid;
use single::tree::Tree;

pub fn build(things: &[optics::Thing], _solids: &[Solid]) -> Tree {
    let made = fast::tree::Tree::new(things);
    let root = made.root;
    let mut tree = Tree { boxes: Vec::new(), links: Vec::new(), balls: Vec::new(), numbers: Vec::new(), root };
    for i in 0..made.boxes.len() {
        tree.boxes.push(made.boxes[i]);
        tree.links.push(made.links[i]);
    }
    for i in 0..made.balls.len() {
        tree.balls.push(made.balls[i]);
        tree.numbers.push(made.numbers[i]);
    }
    tree
}

/// The tree's buffers, for a dump: a name, where it is, and its size in bytes.
pub fn regions(tree: &Tree) -> Vec<(&'static str, usize, usize)> {
    vec![
        ("boxes", tree.boxes.as_ptr() as usize, tree.boxes.len() * 192),
        ("links", tree.links.as_ptr() as usize, tree.links.len() * 64),
        ("balls", tree.balls.as_ptr() as usize, tree.balls.len() * 128),
        ("numbers", tree.numbers.as_ptr() as usize, tree.numbers.len() * 64),
    ]
}
