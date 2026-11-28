use odoo_rust_compute::{count_primes, sum_of_squares_mod};

#[test]
fn test_count_primes_known_values() {
    assert_eq!(count_primes(0), 0);
    assert_eq!(count_primes(1), 0);
    assert_eq!(count_primes(2), 1);
    assert_eq!(count_primes(10), 4);
    assert_eq!(count_primes(100), 25);
    assert_eq!(count_primes(10_000), 1_229);
}

#[test]
fn test_sum_of_squares_mod_known_values() {
    assert_eq!(sum_of_squares_mod(0), 0);
    assert_eq!(sum_of_squares_mod(3), 14);
    assert_eq!(sum_of_squares_mod(10), 385);
}
