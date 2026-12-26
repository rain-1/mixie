(lambda (x)
  (let loop ([x x])
    (make-fn
      x
      'Nat
      (nat-elim
        (make-fn x 'Nat 'Nat)
        '0
        (make-fn
          x
          'Nat
          (make-fn
            x
            'Nat
            (nat-op '+ (list-ref x '0) (successor (list-ref x '1)))))
        (list-ref x '0)))))
