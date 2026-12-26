(load "mini-antt/compiler.ss")

;; A bundle has one fresh entry per changed declaration or dependency identity.
(define-record-type module-entry
  (fields source dependencies code))
(define-record-type module-bundle
  (fields entries recompiled))

(define (build-modules declarations previous)
  (define sources (make-eq-hashtable))
  (define entries (make-eq-hashtable))
  (define visiting (make-eq-hashtable))
  (define rebuilt '())
  (define (module-name? name)
    (and (symbol? name) (not (eq? name 'Nat))))
  (define (snapshot term)
    (if (pair? term)
        (cons (snapshot (car term)) (snapshot (cdr term)))
        term))
  (define (visit name)
    (or (hashtable-ref entries name #f)
        (let ([source (hashtable-ref sources name #f)])
          (unless source (error 'build-modules "missing declaration" name))
          (when (hashtable-ref visiting name #f)
            (error 'build-modules "cyclic imports" name))
          (hashtable-set! visiting name #t)
          (let* ([imports (car source)]
                 ;; Visit in import order, even when map would evaluate
                 ;; its arguments in a different order.
                 [dependencies (reverse
                                (fold-left (lambda (done dep) (cons (visit dep) done))
                                           '() imports))]
                 [old (and previous
                           (hashtable-ref (module-bundle-entries previous) name #f))]
                 [entry
                  (if (and old
                           (equal? source (module-entry-source old))
                           (for-all eq? dependencies (module-entry-dependencies old)))
                      old
                      (let ([code (compile-module imports (cadr source) dependencies)])
                        (set! rebuilt (cons name rebuilt))
                        (make-module-entry source dependencies code)))])
            (hashtable-delete! visiting name)
            (hashtable-set! entries name entry)
            entry))))
  (for-each
    (lambda (declaration)
      (unless (and (list? declaration) (= (length declaration) 3)
                   (module-name? (car declaration))
                   (list? (cadr declaration))
                   (for-all module-name? (cadr declaration)))
        (error 'build-modules "expected (name (import ...) term)" declaration))
      (let ([name (car declaration)] [imports (cadr declaration)])
        (when (hashtable-contains? sources name)
          (error 'build-modules "duplicate declaration" name))
        (let ([seen (make-eq-hashtable)])
          (for-each
            (lambda (import)
              (when (hashtable-contains? seen import)
                (error 'build-modules "duplicate import" name import))
              (hashtable-set! seen import #t))
            imports))
        (hashtable-set! sources name (snapshot (cdr declaration)))))
    declarations)
  (for-each (lambda (declaration) (visit (car declaration))) declarations)
  (make-module-bundle entries (reverse rebuilt)))

(define (compile-module imports term dependencies)
  (let* ([wrapped (fold-right (lambda (name body)
                                (list 'lam name '(pi arg Nat Nat) body))
                              term imports)]
         [signature (fold-right (lambda (_ result) (list 'pi '(pi Nat Nat) result))
                                '(pi Nat Nat) imports)])
    (let-values ([(core type) (elaborate wrapped)])
      (unless (equal? type signature)
        (error 'compile-module "expected an exported Nat -> Nat function" type))
      (fold-left (lambda (code dependency) (apply-fn code (module-entry-code dependency)))
                 ((run (compile-core core)) '())
                 dependencies))))

(define (module-run bundle name n)
  (let ([entry (hashtable-ref (module-bundle-entries bundle) name #f)])
    (unless entry (error 'module-run "unknown module" name))
    (run-nat (lambda (input) (apply-fn (module-entry-code entry) input)) n)))
