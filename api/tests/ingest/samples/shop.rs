use std::collections::HashMap;
use std::fmt;

/// An order and its lines.
pub struct Order {
    pub items: Vec<Item>,
}

pub struct Item {
    pub price: u32,
    pub quantity: u32,
}

impl Order {
    /// The order's total, in cents.
    pub fn total(&self) -> u32 {
        self.items.iter().map(|item| item.price * item.quantity).sum()
    }
}

pub trait Store {
    fn get(&self, id: u32) -> Option<&Order>;
}

pub enum Status {
    Open,
    Paid,
}

#[derive(Default)]
pub struct Memory {
    orders: HashMap<u32, Order>,
}

impl fmt::Display for Order {
    fn fmt(&self, f: &mut fmt::Formatter) -> fmt::Result {
        write!(f, "order with {} items", self.items.len())
    }
}

mod checks {
    pub fn helper() -> bool {
        true
    }
}
