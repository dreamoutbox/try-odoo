const MODULUS: u64 = 1_000_000_007;

/// Count prime numbers less than or equal to `limit` using the Sieve of Eratosthenes.
///
/// # Parameters
/// - `limit`: Upper bound (inclusive) for prime counting.
///
/// # Example
/// `count_primes(10)` returns `4` (primes: 2, 3, 5, 7).
#[no_mangle]
pub extern "C" fn count_primes(limit: u64) -> u64 {
    if limit < 2 {
        return 0;
    }

    let n = limit as usize;
    let mut is_prime = vec![true; n + 1];
    is_prime[0] = false;
    is_prime[1] = false;

    let mut p = 2;
    while p * p <= n {
        if is_prime[p] {
            let mut multiple = p * p;
            while multiple <= n {
                is_prime[multiple] = false;
                multiple += p;
            }
        }
        p += 1;
    }

    is_prime.into_iter().filter(|&flag| flag).count() as u64
}

/// Compute `sum((i * i) % 1_000_000_007 for i in 1..=limit) % 1_000_000_007`.
///
/// # Parameters
/// - `limit`: Upper bound (inclusive) for the summation loop.
///
/// # Example
/// `sum_of_squares_mod(3)` returns `14` (1 + 4 + 9).
#[no_mangle]
pub extern "C" fn sum_of_squares_mod(limit: u64) -> u64 {
    let mut acc: u64 = 0;
    let mut i: u64 = 1;
    while i <= limit {
        let sq = (i % MODULUS) * (i % MODULUS) % MODULUS;
        acc = (acc + sq) % MODULUS;
        i += 1;
    }
    acc
}
