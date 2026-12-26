(lambda (x)
  (let loop ([x x])
    (make-fn
      x
      'Nat
      (nat-elim
        (make-fn x 'Nat 'Nat)
        '42
        (make-fn
          x
          'Nat
          (make-fn
            x
            'Nat
            (nat-op
              '%
              (nat-op '+ (nat-op '* (list-ref x '0) '17) '3)
              '65521)))
        (list-ref x '0)))))
