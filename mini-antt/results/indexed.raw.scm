(lambda (x)
  (let loop ([x x])
    (make-fn
      x
      'Nat
      (vector-head
        (nat-elim
          (make-fn x 'Nat (list 'Vec 'Nat (list-ref x '0)))
          (list 'nil 'Nat)
          (make-fn
            x
            'Nat
            (make-fn
              x
              (list 'Vec 'Nat (list-ref x '0))
              (list
                'push
                (nat-op '+ (list-ref x '2) (list-ref x '1))
                (list-ref x '0))))
          (successor (list-ref x '0)))))))
