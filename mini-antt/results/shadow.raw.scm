(lambda (x)
  (let loop ([x x])
    (make-fn
      x
      'Nat
      (apply-fn
        (make-fn
          x
          'Nat
          (apply-fn
            (make-fn x 'Nat (nat-op '+ (list-ref x '0) (list-ref x '1)))
            '7))
        (nat-op '* (list-ref x '0) '3)))))
