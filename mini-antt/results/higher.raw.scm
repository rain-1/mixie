(lambda (x)
  (let loop ([x x])
    (make-fn
      x
      'Nat
      (apply-fn
        (nat-elim
          (make-fn x 'Nat (make-pi x 'Nat 'Nat))
          (make-fn x 'Nat (list-ref x '0))
          (make-fn
            x
            'Nat
            (make-fn
              x
              (make-pi x 'Nat 'Nat)
              (make-fn
                x
                'Nat
                (apply-fn
                  (list-ref x '1)
                  (nat-op '+ (list-ref x '0) (list-ref x '3))))))
          (list-ref x '0))
        '1))))
