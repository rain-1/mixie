(lambda (x)
  (let loop ([x x])
    (if (eq? x 's)
        'x
        (if (eq? x 'x)
            (list 'quote 'x)
            (if (eq? (car x) 'quote)
                (list 'quote (cadr x))
                (if (eq? (car x) 'walk)
                    (list 'loop (loop (cadr x)))
                    (if (eq? (car x) 'cond)
                        (if (eq? (caadr x) 'else)
                            (loop (cadadr x))
                            (cons
                              'if
                              (cons
                                (loop (caadr x))
                                (cons
                                  (loop (cadadr x))
                                  (cons
                                    (loop (cons 'cond (cddr x)))
                                    '())))))
                        (if (eq? (car x) 'lift)
                            (cons
                              'list
                              (cons
                                (list 'quote 'quote)
                                (cons (loop (cadr x)) '())))
                            (if (eq? (car x) 'loop)
                                (cons
                                  'list
                                  (cons
                                    (list 'quote 'loop)
                                    (cons (loop (cadr x)) '())))
                                (if (eq? (car x) 'later)
                                    (cons
                                      'cons
                                      (cons
                                        (list 'quote (cadr x))
                                        (cons
                                          (loop (cons 'args (cddr x)))
                                          '())))
                                    (if (eq? (car x) 'args)
                                        (if (null? (cdr x))
                                            (list 'quote '())
                                            (cons
                                              'cons
                                              (cons
                                                (loop (cadr x))
                                                (cons
                                                  (loop
                                                    (cons 'args (cddr x)))
                                                  '()))))
                                        (if (eq? (car x) 'eq?)
                                            (cons
                                              'eq?
                                              (cons
                                                (loop (cadr x))
                                                (cons
                                                  (loop (caddr x))
                                                  '())))
                                            (if (eq? (car x) 'cons)
                                                (cons
                                                  'cons
                                                  (cons
                                                    (loop (cadr x))
                                                    (cons
                                                      (loop (caddr x))
                                                      '())))
                                                (if (eq? (car x) 'assq)
                                                    (cons
                                                      'assq
                                                      (cons
                                                        (loop (cadr x))
                                                        (cons
                                                          (loop (caddr x))
                                                          '())))
                                                    (if (eq? (car x)
                                                             'number?)
                                                        (cons
                                                          'number?
                                                          (cons
                                                            (loop (cadr x))
                                                            '()))
                                                        (if (eq? (car x)
                                                                 'symbol?)
                                                            (cons
                                                              'symbol?
                                                              (cons
                                                                (loop
                                                                  (cadr x))
                                                                '()))
                                                            (if (eq? (car x)
                                                                     'pair?)
                                                                (cons
                                                                  'pair?
                                                                  (cons
                                                                    (loop
                                                                      (cadr
                                                                        x))
                                                                    '()))
                                                                (if (eq? (car x)
                                                                         'null?)
                                                                    (cons
                                                                      'null?
                                                                      (cons
                                                                        (loop
                                                                          (cadr
                                                                            x))
                                                                        '()))
                                                                    (if (eq? (car x)
                                                                             'car)
                                                                        (cons
                                                                          'car
                                                                          (cons
                                                                            (loop
                                                                              (cadr
                                                                                x))
                                                                            '()))
                                                                        (if (eq? (car x)
                                                                                 'cdr)
                                                                            (cons
                                                                              'cdr
                                                                              (cons
                                                                                (loop
                                                                                  (cadr
                                                                                    x))
                                                                                '()))
                                                                            (if (eq? (car x)
                                                                                     'caar)
                                                                                (cons
                                                                                  'caar
                                                                                  (cons
                                                                                    (loop
                                                                                      (cadr
                                                                                        x))
                                                                                    '()))
                                                                                (if (eq? (car x)
                                                                                         'cadr)
                                                                                    (cons
                                                                                      'cadr
                                                                                      (cons
                                                                                        (loop
                                                                                          (cadr
                                                                                            x))
                                                                                        '()))
                                                                                    (if (eq? (car x)
                                                                                             'cdar)
                                                                                        (cons
                                                                                          'cdar
                                                                                          (cons
                                                                                            (loop
                                                                                              (cadr
                                                                                                x))
                                                                                            '()))
                                                                                        (if (eq? (car x)
                                                                                                 'cddr)
                                                                                            (cons
                                                                                              'cddr
                                                                                              (cons
                                                                                                (loop
                                                                                                  (cadr
                                                                                                    x))
                                                                                                '()))
                                                                                            (if (eq? (car x)
                                                                                                     'caadr)
                                                                                                (cons
                                                                                                  'caadr
                                                                                                  (cons
                                                                                                    (loop
                                                                                                      (cadr
                                                                                                        x))
                                                                                                    '()))
                                                                                                (if (eq? (car x)
                                                                                                         'cadar)
                                                                                                    (cons
                                                                                                      'cadar
                                                                                                      (cons
                                                                                                        (loop
                                                                                                          (cadr
                                                                                                            x))
                                                                                                        '()))
                                                                                                    (if (eq? (car x)
                                                                                                             'caddr)
                                                                                                        (cons
                                                                                                          'caddr
                                                                                                          (cons
                                                                                                            (loop
                                                                                                              (cadr
                                                                                                                x))
                                                                                                            '()))
                                                                                                        (if (eq? (car x)
                                                                                                                 'cadadr)
                                                                                                            (cons
                                                                                                              'cadadr
                                                                                                              (cons
                                                                                                                (loop
                                                                                                                  (cadr
                                                                                                                    x))
                                                                                                                '()))
                                                                                                            (if (eq? (car x)
                                                                                                                     'caddar)
                                                                                                                (cons
                                                                                                                  'caddar
                                                                                                                  (cons
                                                                                                                    (loop
                                                                                                                      (cadr
                                                                                                                        x))
                                                                                                                    '()))
                                                                                                                (cons
                                                                                                                  'error
                                                                                                                  (cons
                                                                                                                    (list
                                                                                                                      'quote
                                                                                                                      'mix)
                                                                                                                    (cons
                                                                                                                      (list
                                                                                                                        'quote
                                                                                                                        '"unknown static form")
                                                                                                                      (cons
                                                                                                                        (list
                                                                                                                          'quote
                                                                                                                          x)
                                                                                                                        '())))))))))))))))))))))))))))))))))
