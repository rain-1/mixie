(lambda (x)
  (let loop ([x x])
    (if (number? x)
        (list 'quote x)
        (if (eq? x 'Nat)
            (list 'quote 'Nat)
            (if (eq? (car x) 'U)
                (list 'quote x)
                (if (eq? (car x) 'var)
                    (cons
                      'list-ref
                      (cons 'x (cons (list 'quote (cadr x)) '())))
                    (if (eq? (car x) 'pi)
                        (cons
                          'make-pi
                          (cons
                            'x
                            (cons
                              (loop (cadr x))
                              (cons (loop (caddr x)) '()))))
                        (if (eq? (car x) 'lam)
                            (cons
                              'make-fn
                              (cons
                                'x
                                (cons
                                  (loop (cadr x))
                                  (cons (loop (caddr x)) '()))))
                            (if (eq? (car x) 'app)
                                (cons
                                  'apply-fn
                                  (cons
                                    (loop (cadr x))
                                    (cons (loop (caddr x)) '())))
                                (if (eq? (car x) 'suc)
                                    (cons
                                      'successor
                                      (cons (loop (cadr x)) '()))
                                    (if (eq? (car x) '+)
                                        (cons
                                          'nat-op
                                          (cons
                                            (list 'quote '+)
                                            (cons
                                              (loop (cadr x))
                                              (cons
                                                (loop (caddr x))
                                                '()))))
                                        (if (eq? (car x) '*)
                                            (cons
                                              'nat-op
                                              (cons
                                                (list 'quote '*)
                                                (cons
                                                  (loop (cadr x))
                                                  (cons
                                                    (loop (caddr x))
                                                    '()))))
                                            (if (eq? (car x) '%)
                                                (cons
                                                  'nat-op
                                                  (cons
                                                    (list 'quote '%)
                                                    (cons
                                                      (loop (cadr x))
                                                      (cons
                                                        (loop (caddr x))
                                                        '()))))
                                                (if (eq? (car x) 'rec)
                                                    (cons
                                                      'nat-elim
                                                      (cons
                                                        (loop (cadr x))
                                                        (cons
                                                          (loop (caddr x))
                                                          (cons
                                                            (loop
                                                              (cadr
                                                                (cddr x)))
                                                            (cons
                                                              (loop
                                                                (caddr
                                                                  (cddr
                                                                    x)))
                                                              '())))))
                                                    (if (eq? (car x) 'Vec)
                                                        (cons
                                                          'list
                                                          (cons
                                                            (list
                                                              'quote
                                                              'Vec)
                                                            (cons
                                                              (loop
                                                                (cadr x))
                                                              (cons
                                                                (loop
                                                                  (caddr
                                                                    x))
                                                                '()))))
                                                        (if (eq? (car x)
                                                                 'nil)
                                                            (cons
                                                              'list
                                                              (cons
                                                                (list
                                                                  'quote
                                                                  'nil)
                                                                (cons
                                                                  (loop
                                                                    (cadr
                                                                      x))
                                                                  '())))
                                                            (if (eq? (car x)
                                                                     'push)
                                                                (cons
                                                                  'list
                                                                  (cons
                                                                    (list
                                                                      'quote
                                                                      'push)
                                                                    (cons
                                                                      (loop
                                                                        (cadr
                                                                          x))
                                                                      (cons
                                                                        (loop
                                                                          (caddr
                                                                            x))
                                                                        '()))))
                                                                (if (eq? (car x)
                                                                         'head)
                                                                    (cons
                                                                      'vector-head
                                                                      (cons
                                                                        (loop
                                                                          (cadr
                                                                            x))
                                                                        '()))
                                                                    (if (eq? (car x)
                                                                             'List)
                                                                        (cons
                                                                          'list
                                                                          (cons
                                                                            (list
                                                                              'quote
                                                                              'List)
                                                                            (cons
                                                                              (loop
                                                                                (cadr
                                                                                  x))
                                                                              '())))
                                                                        (if (eq? (car x)
                                                                                 'empty)
                                                                            (cons
                                                                              'list
                                                                              (cons
                                                                                (list
                                                                                  'quote
                                                                                  'empty)
                                                                                (cons
                                                                                  (loop
                                                                                    (cadr
                                                                                      x))
                                                                                  '())))
                                                                            (if (eq? (car x)
                                                                                     'cons)
                                                                                (cons
                                                                                  'list
                                                                                  (cons
                                                                                    (list
                                                                                      'quote
                                                                                      'cons)
                                                                                    (cons
                                                                                      (loop
                                                                                        (cadr
                                                                                          x))
                                                                                      (cons
                                                                                        (loop
                                                                                          (caddr
                                                                                            x))
                                                                                        '()))))
                                                                                (if (eq? (car x)
                                                                                         'fold)
                                                                                    (cons
                                                                                      'list-fold
                                                                                      (cons
                                                                                        (loop
                                                                                          (cadr
                                                                                            x))
                                                                                        (cons
                                                                                          (loop
                                                                                            (caddr
                                                                                              x))
                                                                                          (cons
                                                                                            (loop
                                                                                              (cadr
                                                                                                (cddr
                                                                                                  x)))
                                                                                            '()))))
                                                                                    (cons
                                                                                      'error
                                                                                      (cons
                                                                                        (list
                                                                                          'quote
                                                                                          'mini)
                                                                                        (cons
                                                                                          (list
                                                                                            'quote
                                                                                            '"unknown term")
                                                                                          (cons
                                                                                            (list
                                                                                              'quote
                                                                                              x)
                                                                                            '()))))))))))))))))))))))))))
