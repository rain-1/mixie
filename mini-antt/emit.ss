;; Translate checked de Bruijn syntax, without using Mixie's residual program
;; or normalizing the input. This bridge targets the small-universe examples.
(define (antt t names)
  (define (go term) (antt term names))
  (define (call name)
    (string-append "(" name
      (apply string-append (map (lambda (x) (string-append " " (go x))) (cdr t))) ")"))
  (cond
    [(number? t) (number->string t)]
    [(eq? t 'Nat) "ℕ"]
    [else
     (case (car t)
       [(U) (format "(Type ~d)" (cadr t))]
       [(var) (list-ref names (cadr t))]
       [(lam pi)
        (let* ([x (format "v~d" (length names))]
               [a (format "(~a : ~a)" x (go (cadr t)))]
               [b (antt (caddr t) (cons x names))])
          (if (eq? (car t) 'lam) (format "(λ ~a. ~a)" a b) (format "(~a → ~a)" a b)))]
       [(+ * %) (format "(~a ~a ~a)" (go (cadr t)) (car t) (go (caddr t)))]
       [(app) (format "(~a ~a)" (go (cadr t)) (go (caddr t)))]
       [(rec) (call "foldN")]
       [(nil) (call "empty")]
       ;; ListLaws.antt supplies the small-universe list operations.
       [(List) (call "List")]
       [(empty) (call "emptyL")]
       [(cons) (format "(~a ∷ ~a)" (go (cadr t)) (go (caddr t)))]
       [(fold) (call "foldL")]
       [(suc Vec push head) (call (symbol->string (car t)))]
       [else (error 'antt "unknown term" t)])]))

(define (write-terms examples)
  (call-with-output-file "out/mini-antt/terms.antt"
    (lambda (p)
      (for-each
        (lambda (ex)
          (let-values ([(t ty) (elaborate (cadr ex))])
            (fprintf p "~%abbrev pub ~a : ℕ → ℕ~%~a = ~a~%" (car ex) (car ex) (antt t '()))))
        examples))
    'replace))
