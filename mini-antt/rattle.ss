;; Small backend for the first-order residual fold fragment. Only emit
;; candidates here. The production verdict in verify.py gates acceptance.
(import (chezscheme))
(define (emit-walk residual)
  (define (bad) (error 'emit-walk "unsupported loop" residual))
  (define (expr e)
    (cond
      [(and (integer? e) (exact? e) (<= 0 e (- (expt 2 64) 1))) (number->string e)]
      [(eq? e 'v2) "current"]
      [(eq? e 'v1) "i"]
      [(eq? e 'v0) "n"]
      [(and (list? e) (= (length e) 3) (memq (car e) '(+ * modulo)))
       (when (eq? (car e) 'modulo)
         (unless (and (integer? (caddr e)) (> (caddr e) 0)) (bad)))
       (format "(~a ~a ~a)" (expr (cadr e))
               (if (eq? (car e) 'modulo) "%" (car e)) (expr (caddr e)))]
      [else (bad)]))
  (let* ([bindings (cadr (caddr residual))]
         [seed (cadr (cadr bindings))]
         [update (caddr (caddr (cadr (caddr bindings))))])
    (unless (and (integer? seed)
      (equal? residual
        `(lambda (v0)
           (let ([limit v0] [initial ,seed] [step (lambda (v1) (lambda (v2) ,update))])
             (let next ([i 0] [a initial])
               (if (= i limit) a (next (+ i 1) ((step i) a))))))))
      (bad))
    (format "#[total]
pub fn walk(n: u64) -> u64
    ensures { result ≡ specs.walk n }
{
    let mut i = 0u64;
    let mut current = ~au64;
    while i != n {
        current = ~a;
        i = i + 1;
    }
    current
}

#[total]
fn main() -> u8 {
    let _answer = walk(4096);
    0
}
" (expr seed) (expr update))))
(define (emit-indexed residual)
  (unless (equal? residual '(lambda (v0) (let ([v1 v0]) (+ v0 v1))))
    (error 'emit-indexed "expected a projected sum" residual))
  "#[total]
pub fn indexed(n: u64) -> u128
    ensures { result ≡ specs.indexed n }
{
    let v0 = n as u128;
    let v1 = v0;
    v0 + v1
}

")
(define (emit-shadow residual)
  (unless (equal? residual
                  '(lambda (v0)
                     ((lambda (v1) ((lambda (v2) (+ v2 v1)) 7)) (* v0 3))))
    (error 'emit-shadow "expected the lexical shadowing residual" residual))
  "#[total]
pub fn shadow(n: u64) -> u128
    ensures { result ≡ specs.shadow n }
{
    let v0 = n as u128;
    let v1 = v0 * 3;
    let v2 = 7u128;
    v2 + v1
}

")
(define shadow
  (call-with-input-file "out/mini-antt/shadow.scm"
    (lambda (p)
      (let ([residual (read p)])
        (unless (eof-object? (read p))
          (error 'emit-shadow "expected a single residual"))
        (emit-shadow residual)))))
(define indexed (emit-indexed (call-with-input-file "out/mini-antt/indexed-fast.scm" read)))
(define generated (emit-walk (call-with-input-file "out/mini-antt/walk.scm" read)))
(call-with-output-file "out/mini-antt/compiled.rt"
  (lambda (p) (display shadow p) (display indexed p) (display generated p)) 'replace)
