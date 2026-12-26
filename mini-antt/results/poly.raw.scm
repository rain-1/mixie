(lambda (x)
  (let loop ([x x])
    (make-fn
      x
      'Nat
      (apply-fn
        (apply-fn
          (make-fn
            x
            '(U 0)
            (make-fn x (list-ref x '0) (list-ref x '0)))
          'Nat)
        (list-ref x '0)))))
