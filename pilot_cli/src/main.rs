use pilot::BitReader;

fn main() {
    let args: Vec<String> = std::env::args().collect();
    let data = std::fs::read(args[1].as_str()).unwrap();
    let mut br = BitReader::new(&data);
    let mut sum: u64 = 0;
    let mut n = 0u32;
    while !br.eos {
        sum = sum.wrapping_mul(31).wrapping_add(br.read_bits(7) as u64);
        n += 1;
    }
    println!("{} reads, hash {}", n, sum);
}
